import sys
from pathlib import Path

import pandas as pd

SRC_DIR = Path(__file__).resolve().parent.parent / "src"
sys.path.insert(0, str(SRC_DIR))

from reconcile import clean, join_and_aggregate, compute_variance_and_flag, pipeline_health_summary  # noqa: E402


def test_full_outer_join_keeps_unmatched_rows():
    forecast = pd.DataFrame(
        {"sku": ["A", "B"], "store_id": ["S1", "S1"], "month": ["2026-07", "2026-07"], "forecast_qty": [100, 50]}
    )
    actuals = pd.DataFrame(
        {"sku": ["A", "C"], "store_id": ["S1", "S1"], "month": ["2026-07", "2026-07"], "actual_qty": [90, 30]}
    )
    forecast, actuals = clean(forecast, actuals)
    merged = join_and_aggregate(forecast, actuals)

    # A matched, B forecast-only, C actuals-only -- all three rows must survive
    assert len(merged) == 3
    row_b = merged[merged["sku"] == "B"].iloc[0]
    assert row_b["actual_qty"] == 0
    row_c = merged[merged["sku"] == "C"].iloc[0]
    assert row_c["forecast_qty"] == 0


def test_variance_and_flag_thresholds():
    df = pd.DataFrame(
        {
            "sku": ["A", "B", "C", "D"],
            "store_id": ["S1"] * 4,
            "month": ["2026-07"] * 4,
            "forecast_qty": [100, 100, 100, 0],
            "actual_qty": [100, 150, 70, 20],
        }
    )
    result = compute_variance_and_flag(df, threshold=0.20)
    flags = dict(zip(result["sku"], result["flag"]))
    assert flags["A"] == "IN_RANGE"       # 0% variance
    assert flags["B"] == "UNDER_FORECAST"  # +50% -- actual exceeded forecast
    assert flags["C"] == "OVER_FORECAST"   # -30% -- actual fell short of forecast
    assert flags["D"] == "NO_FORECAST"     # forecast_qty == 0


def test_pipeline_health_summary_counts():
    output = pd.DataFrame(
        {
            "flag": ["IN_RANGE", "OVER_FORECAST", "UNDER_FORECAST", "NO_FORECAST"],
            "variance_pct": [0.0, -0.3, 0.5, pd.NA],
        }
    )
    health = pipeline_health_summary(raw_forecast_rows=10, raw_actuals_rows=12, output=output)
    assert health["reconciled_rows_out"] == 4
    assert health["null_variance_pct_rows"] == 1
    assert health["over_forecast_count"] == 1
    assert health["under_forecast_count"] == 1
