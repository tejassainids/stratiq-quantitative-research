
from src.data.yahoo_provider import YahooFinanceProvider
from src.ml.forecaster import MultiHorizonForecaster

provider = YahooFinanceProvider()

data = provider.get_historical_data("RELIANCE.NS")

print("Historical data:", data.shape)

forecaster = MultiHorizonForecaster(
    horizons=(1, 5, 10, 20),
)

results = forecaster.train(data)

for horizon, details in results["horizons"].items():
    print(f"\n{horizon}")
    print("Selected model:", details["selected_model"])

    for model_name, model_result in details["models"].items():
        print(model_name, model_result["metrics"])

forecasts = forecaster.predict(data)

print("\nLATEST FORECASTS")
for horizon, forecast in forecasts["forecasts"].items():
    print(horizon, forecast)
