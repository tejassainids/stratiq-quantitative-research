
"""Test walk-forward validation using historical NSE data."""

from src.data.yahoo_provider import YahooFinanceProvider
from src.ml.walk_forward import WalkForwardValidator


def main() -> None:
    print("Downloading historical data...")

    provider = YahooFinanceProvider()
    data = provider.get_historical_data("RELIANCE.NS")

    if data is None or data.empty:
        raise RuntimeError("Unable to retrieve historical stock data.")

    print(f"Historical data: {data.shape}")

    validator = WalkForwardValidator(
        horizons=(1, 5, 10, 20),
        n_splits=5,
        test_size=0.10,
        min_train_size=60,
    )

    results = validator.evaluate(data)

    print("\nWALK-FORWARD VALIDATION RESULTS")
    print("=" * 55)

    for horizon, models in results["horizons"].items():

        print(f"\n{'=' * 55}")
        print(horizon)
        print("=" * 55)

        for model_name, details in models.items():

            print(f"\nModel: {model_name}")

            if "average_metrics" not in details:
                print(details.get("note", "No validation results."))
                continue

            model_metrics = details["average_metrics"]
            benchmark_metrics = details["benchmark_average_metrics"]

            print("\nModel metrics:")
            for metric, value in model_metrics.items():
                print(f"  {metric}: {value}")

            print("\nZero-return benchmark:")
            for metric, value in benchmark_metrics.items():
                print(f"  {metric}: {value}")

            print("\nBenchmark comparison:")
            print(
                "  Beats benchmark MAE:",
                details["beats_benchmark_mae"],
            )
            print(
                "  Beats benchmark RMSE:",
                details["beats_benchmark_rmse"],
            )
            print(
                "  Beats benchmark overall:",
                details["beats_benchmark"],
            )

    print("\nValidation completed.")


if __name__ == "__main__":
    main()
