"""Angel One SmartAPI market data provider (read-only)."""

import json
import re
from datetime import datetime, timedelta
from pathlib import Path

import pandas as pd
import pyotp
import requests
from dotenv import load_dotenv
from SmartApi import SmartConnect

from src.data.base import BaseDataProvider


INSTRUMENT_MASTER_URL = (
    "https://margincalculator.angelone.in/"
    "OpenAPI_File/files/OpenAPIScripMaster.json"
)

INTERVALS = {
    "1m": "ONE_MINUTE",
    "3m": "THREE_MINUTE",
    "5m": "FIVE_MINUTE",
    "10m": "TEN_MINUTE",
    "15m": "FIFTEEN_MINUTE",
    "30m": "THIRTY_MINUTE",
    "1h": "ONE_HOUR",
    "1d": "ONE_DAY",
}


class AngelOneProvider(BaseDataProvider):
    """Read-only Angel One provider for NSE equity market data."""

    def __init__(self):
        load_dotenv()

        import os

        self.api_key = os.getenv("ANGELONE_API_KEY")
        self.client_code = os.getenv("ANGELONE_CLIENT_CODE")
        self.pin = os.getenv("ANGELONE_PIN")
        self.totp_secret = os.getenv("ANGELONE_TOTP_SECRET")

        if not all([
            self.api_key,
            self.client_code,
            self.pin,
            self.totp_secret,
        ]):
            raise ValueError("Missing Angel One credentials in .env")

        self.smart_api = None
        self.instruments = {}
        self.jwt_token = None
        self.feed_token = None
        self._login()
        self._load_instruments()

    def _login(self):
        """Create an authenticated SmartAPI session.

        Stores the JWT auth token and feed token returned by the login
        response so they can be reused for market-data endpoints and the
        SmartWebSocketV2 feed without re-authenticating.
        """
        self.smart_api = SmartConnect(api_key=self.api_key)

        otp = pyotp.TOTP(self.totp_secret).now()

        response = self.smart_api.generateSession(
            self.client_code,
            self.pin,
            otp,
        )

        if not response or response.get("status") is not True:
            message = (
                response.get("message", "Unknown authentication error")
                if response else "Empty authentication response"
            )
            raise ConnectionError(f"Angel One login failed: {message}")

        login_data = response.get("data") or {}
        self.jwt_token = login_data.get("jwtToken")
        self.feed_token = login_data.get("feedToken")

        if not self.jwt_token or not self.feed_token:
            raise ConnectionError(
                "Angel One login succeeded but JWT or feed token is missing."
            )

    def _load_instruments(self):
        """Load and cache NSE equity instrument tokens."""
        cache_file = Path("data/reference/angelone_instruments.json")
        cache_file.parent.mkdir(parents=True, exist_ok=True)

        use_cache = False

        if cache_file.exists():
            age = datetime.now().timestamp() - cache_file.stat().st_mtime
            use_cache = age < 24 * 60 * 60

        if use_cache:
            with cache_file.open("r") as file:
                self.instruments = json.load(file)
            return

        response = requests.get(INSTRUMENT_MASTER_URL, timeout=60)
        response.raise_for_status()

        records = response.json()

        for item in records:
            exchange = item.get("exch_seg", "").upper()
            symbol = item.get("symbol", "")

            if (
                exchange in {"NSE", "NSE_CM"}
                and symbol.endswith("-EQ")
            ):
                name = item.get("name", "").upper()
                self.instruments[name] = {
                    "symbol": symbol,
                    "token": str(item["token"]),
                }

        if not self.instruments:
            raise RuntimeError("No NSE equity instruments found.")

        with cache_file.open("w") as file:
            json.dump(self.instruments, file)

    def _get_instrument(self, symbol):
        """Resolve a stock name to its NSE equity instrument."""
        symbol = symbol.strip().upper()

        if symbol.endswith("-EQ"):
            symbol = symbol[:-3]

        instrument = self.instruments.get(symbol)

        if instrument is None:
            raise ValueError(
                f"NSE equity symbol not found: {symbol}"
            )

        return instrument

    def get_historical_data(
        self,
        symbol: str,
        period: str = "1y",
        interval: str = "1d",
    ) -> pd.DataFrame:
        """Fetch historical OHLCV candles for an NSE equity."""

        if interval not in INTERVALS:
            raise ValueError(
                f"Unsupported interval: {interval}. "
                f"Choose from {list(INTERVALS)}"
            )

        match = re.fullmatch(r"(\d+)(d|mo|y)", period.lower())

        if not match:
            raise ValueError(
                "Period must look like 30d, 6mo or 1y."
            )

        amount, unit = int(match.group(1)), match.group(2)

        end = datetime.now()
        if unit == "d":
            start = end - timedelta(days=amount)
        elif unit == "mo":
            start = end - pd.DateOffset(months=amount)
        else:
            start = end - pd.DateOffset(years=amount)

        start = pd.Timestamp(start).to_pydatetime()

        max_days = {
            "ONE_MINUTE": 30,
            "THREE_MINUTE": 60,
            "FIVE_MINUTE": 100,
            "TEN_MINUTE": 100,
            "FIFTEEN_MINUTE": 200,
            "THIRTY_MINUTE": 200,
            "ONE_HOUR": 400,
            "ONE_DAY": 2000,
        }[INTERVALS[interval]]

        if (end - start).days > max_days:
            raise ValueError(
                f"{interval} supports at most {max_days} days "
                "per request. Use a shorter period or request "
                "separate date ranges."
            )

        instrument = self._get_instrument(symbol)

        params = {
            "exchange": "NSE",
            "symboltoken": instrument["token"],
            "interval": INTERVALS[interval],
            "fromdate": start.strftime("%Y-%m-%d %H:%M"),
            "todate": end.strftime("%Y-%m-%d %H:%M"),
        }

        response = self.smart_api.getCandleData(params)

        if not response or response.get("status") is not True:
            message = (
                response.get("message", "Unknown API error")
                if response else "Empty API response"
            )
            raise RuntimeError(
                f"Angel One historical data failed: {message}"
            )

        candles = response.get("data") or []

        if not candles:
            raise ValueError(
                f"No historical candles returned for {symbol}."
            )

        data = pd.DataFrame(
            candles,
            columns=[
                "Datetime", "Open", "High",
                "Low", "Close", "Volume",
            ],
        )

        data["Datetime"] = pd.to_datetime(
            data["Datetime"], errors="coerce"
        )

        data = data.set_index("Datetime")

        for column in ["Open", "High", "Low", "Close", "Volume"]:
            data[column] = pd.to_numeric(
                data[column], errors="coerce"
            )

        data.index.name = "Date"
        data = data.dropna().sort_index()

        return data

    def get_ltp(self, symbol: str) -> float:
        """Retrieve the latest traded price (read-only)."""
        instrument = self._get_instrument(symbol)

        response = self.smart_api.ltpData(
            "NSE",
            instrument["symbol"],
            instrument["token"],
        )

        if not response or response.get("status") is not True:
            raise RuntimeError("Angel One LTP request failed.")

        return float(response["data"]["ltp"])

    def get_quotes(self, symbols: list[str]) -> dict[str, dict]:
        """Fetch live LTP quotes for multiple symbols in one request.

        Uses Angel One's market data REST endpoint. Resolves each symbol
        through the existing NSE equity instrument master and batches the
        tokens into a single request (max 50 symbols per request per
        Angel One limits).

        Args:
            symbols: List of NSE equity symbols (e.g. ["RELIANCE", "TCS"]).

        Returns:
            A dict mapping each symbol to a normalized quote dict:
            {"symbol", "exchange", "token", "last_traded_price", "timestamp"}.
            Symbols that could not be resolved or quoted are omitted.

        Raises:
            ValueError: If the symbol list is empty.
            RuntimeError: If the market data request fails.
        """

        if not symbols:
            raise ValueError("At least one symbol is required.")

        if len(symbols) > 50:
            raise ValueError(
                "Maximum of 50 symbols per quote request is supported."
            )

        exchange_tokens = []
        resolved = {}

        for symbol in symbols:
            try:
                instrument = self._get_instrument(symbol)
            except ValueError:
                continue

            exchange_tokens.append({
                "exchange": "NSE",
                "symboltoken": instrument["token"],
            })
            resolved[instrument["token"]] = {
                "symbol": symbol,
                "exchange": "NSE",
                "token": instrument["token"],
            }

        if not exchange_tokens:
            return {}

        if self.smart_api is None:
            raise RuntimeError("Angel One session is not authenticated.")

        response = self.smart_api.getMarketData(
            mode=1,
            exchangeTokens=exchange_tokens,
        )

        if not response or response.get("status") is not True:
            message = (
                response.get("message", "Unknown market data error")
                if response else "Empty market data response"
            )
            raise RuntimeError(f"Angel One market data failed: {message}")

        quotes: dict[str, dict] = {}

        for item in response.get("data") or []:
            token = str(item.get("symboltoken") or item.get("token") or "")
            info = resolved.get(token)
            if info is None:
                continue

            last_price = item.get("lastTradedPrice")
            if last_price is None:
                continue

            try:
                last_price = float(last_price)
            except (TypeError, ValueError):
                continue

            symbol = info["symbol"]
            quotes[symbol] = {
                "symbol": symbol,
                "exchange": info["exchange"],
                "token": info["token"],
                "last_traded_price": last_price,
                "timestamp": item.get("exchangeTimeStamp")
                or item.get("timestamp"),
            }

        return quotes

    def logout(self):
        """End the authenticated session."""
        if self.smart_api is not None:
            self.smart_api.terminateSession(self.client_code)
            self.smart_api = None

