
from src.ai.config import AppConfig
from src.ai.risk_controller import RiskController
from src.risk.position_sizing import PositionSizer

capital = 25000

config = AppConfig()
config.set_capital(capital)

sizer = PositionSizer(
    equity=capital,
    risk_percentage=config.risk.risk_percentage,
    max_position_value=capital * config.risk.max_allocation_per_stock,
)

entry = 1335.70
stop = 1277.21
target = 1452.67

quantity = sizer.calculate_quantity(entry, stop)

trade = {
    "symbol": "RELIANCE.NS",
    "direction": "bullish",
    "position_type": "long",
    "entry_price": entry,
    "stop_loss": stop,
    "target_1": target,
    "quantity": quantity,
}

controller = RiskController(config)

result = controller.validate_trade(
    trade=trade,
    context={
        "data_quality": "valid",
        "data_freshness": "current",
    },
    capital=capital,
)

print("Capital:", capital)
print("Risk percentage:", config.risk.risk_percentage)
print("Maximum allowed risk:", result["metrics"].get("maximum_allowed_trade_risk"))
print("Quantity:", quantity)
print("Actual risk:", result["metrics"].get("risk_amount"))
print("Position value:", result["metrics"].get("position_value"))
print("Approved:", result["approved"])
print("Violations:", result["violations"])
