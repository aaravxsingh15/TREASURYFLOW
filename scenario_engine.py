"""
Scenario engine.

Takes the category-level forecast produced by forecasting.forecast_categories
and applies a set of percentage shocks (Base Case / Mild Stress / Severe
Stress / Custom) to specific cash-flow drivers, then rebuilds the projected
liquidity path so it can be compared against the unadjusted baseline.
"""

import numpy as np
import pandas as pd

import config
import forecasting

# Maps scenario parameter keys -> the cash-flow category column they shock.
_PARAM_TO_COLUMN = {
    "customer_withdrawals_pct": "customer_withdrawals",
    "customer_deposits_pct": "customer_deposits",
    "loan_repayments_pct": "loan_repayments",
    "loan_disbursements_pct": "loan_disbursements",
    "market_outflows_pct": "market_outflows",
    "market_inflows_pct": "market_inflows",
    "debt_maturities_pct": "debt_maturities",
    "interest_income_pct": "interest_income",
    "asset_sales_pct": "asset_sales",
}


def resolve_scenario_params(scenario_key: str, overrides: dict = None) -> dict:
    if scenario_key == "CUSTOM":
        params = dict(config.CUSTOM_SCENARIO_DEFAULTS)
    else:
        params = dict(config.SCENARIOS.get(scenario_key, config.SCENARIOS["BASE_CASE"]))
    if overrides:
        for k, v in overrides.items():
            if k in params:
                params[k] = float(v)
    return params


def apply_scenario(df: pd.DataFrame, scenario_key: str, horizon: int = config.DEFAULT_HORIZON,
                    overrides: dict = None, one_off_shock: float = 0.0,
                    initial_cash_override: float = None,
                    buffer_override: float = None,
                    cached_forecast: dict = None) -> dict:
    """Build a scenario-adjusted projection and return it alongside the
    unadjusted baseline projection for comparison.

    `cached_forecast` may be a previously computed
    forecasting.forecast_categories(df, horizon) result, to avoid refitting
    every category's model on each scenario/stress-test run."""
    params = resolve_scenario_params(scenario_key, overrides)

    result = cached_forecast if cached_forecast is not None else forecasting.forecast_categories(df, horizon)
    baseline = forecasting.build_forecast_from_categories(result)
    categories = {k: v.copy() for k, v in result["categories"].items()}

    for param_key, col in _PARAM_TO_COLUMN.items():
        pct = params.get(param_key, 0)
        if pct:
            categories[col] = np.clip(categories[col] * (1 + pct / 100.0), 0, None)

    inflow_forecast = np.sum([categories[c] for c in config.INFLOW_COLUMNS], axis=0)
    outflow_forecast = np.sum([categories[c] for c in config.OUTFLOW_COLUMNS], axis=0)

    hist = result["history"]
    last_closing = initial_cash_override if initial_cash_override is not None else float(hist["closing_cash"].iloc[-1])
    last_buffer = buffer_override if buffer_override is not None else float(hist["minimum_liquidity_buffer"].iloc[-1])

    net_flow = inflow_forecast - outflow_forecast
    if one_off_shock:
        # Applied on the first day of the horizon as a discrete event (e.g. a
        # large debt maturity or an operational payment spike).
        net_flow = net_flow.copy()
        net_flow[0] -= one_off_shock

    closing_cash = last_closing + np.cumsum(net_flow)

    frame = pd.DataFrame({
        "date": baseline["frame"]["date"],
        "projected_inflows": np.round(inflow_forecast, 2),
        "projected_outflows": np.round(outflow_forecast, 2),
        "projected_net_cash_flow": np.round(net_flow, 2),
        "projected_closing_cash": np.round(closing_cash, 2),
        "projected_buffer": round(last_buffer, 2),
    })
    frame["projected_buffer_coverage"] = (frame["projected_closing_cash"] / frame["projected_buffer"]).round(3)

    return {
        "scenario_key": scenario_key,
        "params": params,
        "one_off_shock": one_off_shock,
        "frame": frame,
        "baseline_frame": baseline["frame"],
        "horizon": horizon,
    }


def compare_to_baseline(scenario_result: dict) -> dict:
    frame = scenario_result["frame"]
    baseline = scenario_result["baseline_frame"]
    return {
        "dates": frame["date"].tolist(),
        "baseline_closing_cash": baseline["projected_closing_cash"].tolist(),
        "scenario_closing_cash": frame["projected_closing_cash"].tolist(),
        "buffer": frame["projected_buffer"].tolist(),
    }
