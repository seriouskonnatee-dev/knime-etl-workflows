"""
Generates the two synthetic Excel-style source exports (raw_forecast,
raw_actuals) that the KNIME workflow (documented in docs/design.md) and the
pandas reference implementation (reconcile.py) both operate on.

Committed as CSV under sample_data/ for zero-dependency portability; a KNIME
Excel Reader node would point at the .xlsx equivalents in production.
"""
from __future__ import annotations

import random
from pathlib import Path

import numpy as np
import pandas as pd

SEED = 7
random.seed(SEED)
np.random.seed(SEED)

OUT_DIR = Path(__file__).resolve().parent.parent / "sample_data"

STORES = [f"ST-{i:03d}" for i in range(1, 9)]
SKUS = [f"SKU-{10000 + i}" for i in range(40)]
MONTHS = ["2026-05", "2026-06", "2026-07"]


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    forecast_rows = []
    actual_rows = []

    for month in MONTHS:
        for store in STORES:
            # Not every SKU is forecast (some are new) or sold (some out of stock)
            forecast_skus = np.random.choice(SKUS, size=int(len(SKUS) * 0.9), replace=False)
            actual_skus = np.random.choice(SKUS, size=int(len(SKUS) * 0.9), replace=False)

            base_demand = {sku: np.random.uniform(20, 200) for sku in SKUS}

            for sku in forecast_skus:
                forecast_rows.append(
                    {
                        "sku": sku,
                        "store_id": store,
                        "month": month,
                        "forecast_qty": int(base_demand[sku]),
                    }
                )
            for sku in actual_skus:
                # actuals deviate from the base demand used for forecasting,
                # so real variance shows up in the reconciliation
                noise = np.random.normal(loc=1.0, scale=0.25)
                actual_rows.append(
                    {
                        "sku": sku,
                        "store_id": store,
                        "month": month,
                        "actual_qty": max(0, int(base_demand[sku] * noise)),
                    }
                )

    pd.DataFrame(forecast_rows).to_csv(OUT_DIR / "raw_forecast.csv", index=False)
    pd.DataFrame(actual_rows).to_csv(OUT_DIR / "raw_actuals.csv", index=False)
    print(f"Wrote {len(forecast_rows)} forecast rows and {len(actual_rows)} actual rows to {OUT_DIR}")


if __name__ == "__main__":
    main()
