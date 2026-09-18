"""
Stress-test engine.

Runs the predefined stress scenarios (deposit run, market shock, large debt
maturity, combined stress, operational payment spike) through the scenario
engine and derives the standard stress-test output set: lowest cash balance,
days below buffer, maximum funding gap, first breach date and required
emergency funding.

This is an educational simulation only and does not implement any
regulatory liquidity stress-testing framework (e.g. LCR/NSFR/ILAAP).
"""

import pandas as pd

import config
import scenario_engine


def run_stress_test(df: pd.DataFrame, stress_key: str, horizon: int = config.DEFAULT_HORIZON,
                     overrides: dict = None, cached_forecast: dict = None) -> dict:
    preset = dict(config.STRESS_TESTS.get(stress_key, config.STRESS_TESTS["COMBINED_STRESS"]))
    one_off_shock = preset.pop("one_off_shock", 0.0)
    label = preset.pop("label", stress_key)
    description = preset.pop("description", "")

    if overrides:
        overrides = dict(overrides)
        one_off_shock = float(overrides.pop("one_off_shock", one_off_shock))
        preset.update(overrides)

    result = scenario_engine.apply_scenario(
        df, scenario_key="CUSTOM", horizon=horizon, overrides=preset, one_off_shock=one_off_shock,
        cached_forecast=cached_forecast,
    )
    frame = result["frame"]

    below_buffer = frame["projected_closing_cash"] < frame["projected_buffer"]
    lowest_idx = frame["projected_closing_cash"].idxmin()

    if below_buffer.any():
        first_breach_row = frame.loc[below_buffer.idxmax()]
        first_breach_date = str(first_breach_row["date"])
        gap_series = (frame["projected_buffer"] - frame["projected_closing_cash"]).clip(lower=0)
        max_funding_gap = float(gap_series.max())
        required_emergency_funding = round(max_funding_gap * 1.10, 2)  # 10% margin of safety
    else:
        first_breach_date = None
        max_funding_gap = 0.0
        required_emergency_funding = 0.0

    output = {
        "stress_key": stress_key,
        "label": label,
        "description": description,
        "params": preset,
        "one_off_shock": one_off_shock,
        "frame": frame,
        "baseline_frame": result["baseline_frame"],
        "lowest_cash_balance": round(float(frame["projected_closing_cash"].min()), 2),
        "lowest_cash_date": str(frame.loc[lowest_idx, "date"]),
        "days_below_buffer": int(below_buffer.sum()),
        "max_funding_gap": round(max_funding_gap, 2),
        "first_breach_date": first_breach_date,
        "required_emergency_funding": required_emergency_funding,
        "horizon": horizon,
    }
    return output


def run_all_stress_tests(df: pd.DataFrame, horizon: int = config.DEFAULT_HORIZON) -> list:
    import forecasting
    cached_forecast = forecasting.forecast_categories(df, horizon)
    results = []
    for key in config.STRESS_TESTS:
        r = run_stress_test(df, key, horizon, cached_forecast=cached_forecast)
        results.append({
            "stress_key": r["stress_key"],
            "label": r["label"],
            "description": r["description"],
            "lowest_cash_balance": r["lowest_cash_balance"],
            "lowest_cash_date": r["lowest_cash_date"],
            "days_below_buffer": r["days_below_buffer"],
            "max_funding_gap": r["max_funding_gap"],
            "first_breach_date": r["first_breach_date"],
            "required_emergency_funding": r["required_emergency_funding"],
        })
    return results
