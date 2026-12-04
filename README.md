# AI Quant Trading System

A Python-based quantitative trading research platform, initially focused on
Indian NSE stocks. Built for education and research — not for live trading.

## Objectives

- Quantitative trading strategies
- Technical indicators
- Machine Learning models
- AI-powered market analysis using Ollama
- Historical backtesting
- Risk management
- Paper trading
- Interactive Streamlit dashboard
- Future broker API integration (Zerodha Kite Connect)

> **Important:** This is an educational and research project. Do **not** implement
> live trading or automated order execution at this stage. Never connect real
> broker credentials or place orders with real money.

## Architecture

```
AI-Quant-Trading/
├── data/            # Raw and processed market data
├── notebooks/       # Jupyter notebooks for research & exploration
├── src/             # Application source code
│   ├── data/        # Data acquisition & management
│   ├── indicators/  # Technical indicators
│   ├── strategies/  # Trading strategies
│   ├── backtesting/ # Historical backtesting engine
│   ├── risk/        # Risk management
│   ├── ai/          # AI-powered market analysis (Ollama)
│   └── utils/       # Shared utilities (logging, config, etc.)
├── dashboard/       # Streamlit dashboard
├── models/          # Serialized ML models
├── tests/           # Test suite
├── config/          # Configuration files
├── logs/            # Application logs
├── main.py          # Application entry point
├── requirements.txt # Python dependencies
├── .env.example     # Example environment variables (no real credentials)
├── .gitignore       # Git ignore rules
└── README.md        # Project overview
```

## Setup

1. Clone or open this project directory.
2. Create a virtual environment (recommended):

   ```bash
   python -m venv .venv
   source .venv/bin/activate   # macOS/Linux
   # .venv\Scripts\activate    # Windows
   ```

3. Install dependencies:

   ```bash
   pip install -r requirements.txt
   ```

4. Configure environment variables:

   ```bash
   cp .env.example .env
   # Edit .env with your own values (never commit real credentials)
   ```

5. Run the application:

   ```bash
   python main.py
   ```

## Roadmap

| Phase | Component | Status |
|-------|-----------|--------|
| 1 | Project scaffolding (structure, entry point, config) | Complete |
| 2 | Data acquisition & management (NSE) | Planned |
| 3 | Technical indicators | Planned |
| 4 | Trading strategies | Planned |
| 5 | Historical backtesting engine | Planned |
| 6 | Risk management | Planned |
| 7 | AI-powered market analysis (Ollama) | Planned |
| 8 | Paper trading | Planned |
| 9 | Streamlit dashboard | Planned |
| 10 | Zerodha Kite Connect broker integration | Future |

## Safety Disclaimer

This project is for **educational and research purposes only**.

- It does not constitute financial advice.
- Do not use it for live trading or automated order execution.
- Never hardcode or commit real API keys, passwords, or broker credentials.
- The authors are not responsible for any financial losses.

## Contributing

This is a personal research project. Feel free to fork and adapt for your own
learning. Keep the code modular, documented (PEP 8, type hints, docstrings),
and free of hardcoded secrets.
