"""Tests a saved model on the wines that were kept aside. It trains nothing."""

import os
from pathlib import Path

import joblib
from threadpoolctl import threadpool_limits
from train import DATA, MODEL, load, report


def main() -> None:
    model = joblib.load(Path(os.environ["FACTORY_MODEL"], MODEL))
    measurements, alcohol = load(DATA / "test.csv")
    with threadpool_limits(1):
        report(model, measurements, alcohol)


if __name__ == "__main__":
    main()
