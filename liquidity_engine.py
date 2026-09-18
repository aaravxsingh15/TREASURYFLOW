"""
Core cash-flow / liquidity engine.

Given a daily cash-flow DataFrame (as produced by generate_data.py or a
forecast/scenario module), compute the standard treasury metrics used
throughout the dashboard: inflow/outflow totals, net and cumulative cash
flow, liquidity surplus/gap, buffer coverage and liquidity runway.
"""

import numpy as np
import pandas as pd

import config


def add_core_metrics(df: pd.DataFrame) -> pd.DataFrame:
    """Return a copy of df with total_inflows/outflows and derived liquidity
    metrics recomputed from the raw cash-flow category columns."""
    out = df.copy()

    inflow_cols = [c for c in config.INFLOW_COLUMNS if c in out.columns]
    outflow_cols = [c for c in config.OUTFLOW_COLUMNS if c in out.columns]

    out["total_inflows"] = out[inflow_cols].sum(axis=1)
    out["total_outflows"] = out[outflow_cols].sum(axis=1)
    out["net_cash_flow"] = out["total_inflows"] - out["total_outflows"]
    out["cumulative_cash_flow"] = out["net_cash_flow"].cumsum()

    if "closing_cash" not in out.columns or out["closing_cash"].isna().any():
        opening0 = out["opening_cash"].iloc[0]
        out["closing_cash"] = opening0 + out["cumulative_cash_flow"]

    if "minimum_liquidity_buffer" not in out.columns:
        out["minimum_liquidity_buffer"] = config.BASE_LIQUIDITY_BUFFER

    out["liquidity_surplus"] = out["closing_cash"] - out["minimum_liquidity_buffer"]
    out["liquidity_gap"] = out["liquidity_surplus"].apply(lambda x: abs(x) if x < 0 else 0.0)
    out["buffer_coverage_ratio"] = (out["closing_cash"] / out["minimum_liquidity_buffer"]).round(3)

    out["liquidity_runway_days"] = _liquidity_runway(out)
    return out


def _liquidity_runway(df: pd.DataFrame, window: int = 30) -> pd.Series:
    """Days of runway if cash kept burning at the trailing average net burn
    rate. Infinite (represented as np.inf) when the trailing trend is flat
    or growing."""
    trailing_net = df["net_cash_flow"].rolling(window, min_periods=5).mean()
    runway = pd.Series(np.inf, index=df.index)
    burn_mask = trailing_net < 0
    runway[burn_mask] = df.loc[burn_mask, "closing_cash"] / trailing_net[burn_mask].abs()
    runway = runway.clip(lower=0)
    return runway.round(1)


def compute_kpis(df: pd.DataFrame, forecast_df: pd.DataFrame = None) -> dict:
    """Executive dashboard KPI set. `df` is historical (with core metrics
    already added); `forecast_df` is an optional projected DataFrame with
    the same metrics for forward-looking KPIs."""
    latest = df.iloc[-1]

    kpis = {
        "current_cash_position": round(float(latest["closing_cash"]), 2),
        "minimum_required_buffer": round(float(latest["minimum_liquidity_buffer"]), 2),
        "liquidity_surplus": round(float(latest["liquidity_surplus"]), 2),
        "liquidity_runway_days": latest["liquidity_runway_days"],
        "largest_daily_outflow": round(float(df["total_outflows"].max()), 2),
        "buffer_coverage_ratio": round(float(latest["buffer_coverage_ratio"]), 2),
    }

    if forecast_df is not None and len(forecast_df) > 0:
        kpis["projected_closing_cash_horizon"] = round(float(forecast_df["projected_closing_cash"].iloc[-1]), 2)
        kpis["lowest_projected_cash_balance"] = round(float(forecast_df["projected_closing_cash"].min()), 2)
        min_row = forecast_df.loc[forecast_df["projected_closing_cash"].idxmin()]
        kpis["lowest_projected_cash_date"] = str(min_row["date"])
        gap_series = forecast_df["projected_closing_cash"] - forecast_df["projected_buffer"]
        max_gap = float((-gap_series[gap_series < 0]).max()) if (gap_series < 0).any() else 0.0
        kpis["projected_funding_gap"] = round(max_gap, 2)
    else:
        kpis["projected_closing_cash_horizon"] = None
        kpis["lowest_projected_cash_balance"] = None
        kpis["lowest_projected_cash_date"] = None
        kpis["projected_funding_gap"] = 0.0

    return kpis


def category_breakdown(df: pd.DataFrame, last_n_days: int = 30) -> dict:
    """Average daily contribution of each inflow/outflow category over the
    trailing `last_n_days`, used for the category breakdown chart."""
    window = df.tail(last_n_days)
    inflow_cols = [c for c in config.INFLOW_COLUMNS if c in window.columns]
    outflow_cols = [c for c in config.OUTFLOW_COLUMNS if c in window.columns]

    inflows = {c: round(float(window[c].mean()), 3) for c in inflow_cols}
    outflows = {c: round(float(window[c].mean()), 3) for c in outflow_cols}
    return {"inflows": inflows, "outflows": outflows}


def waterfall_data(df: pd.DataFrame, last_n_days: int = 30) -> dict:
    """Opening cash -> category deltas -> closing cash, aggregated over the
    trailing `last_n_days`, for the cash-flow waterfall chart."""
    window = df.tail(last_n_days)
    opening = float(window["opening_cash"].iloc[0])
    closing = float(window["closing_cash"].iloc[-1])

    inflow_cols = [c for c in config.INFLOW_COLUMNS if c in window.columns]
    outflow_cols = [c for c in config.OUTFLOW_COLUMNS if c in window.columns]

    labels = ["Opening Cash"]
    values = [opening]
    measures = ["absolute"]

    for c in inflow_cols:
        labels.append(c.replace("_", " ").title())
        values.append(round(float(window[c].sum()), 2))
        measures.append("relative")

    for c in outflow_cols:
        labels.append(c.replace("_", " ").title())
        values.append(-round(float(window[c].sum()), 2))
        measures.append("relative")

    labels.append("Closing Cash")
    values.append(closing)
    measures.append("total")

    return {"labels": labels, "values": values, "measures": measures}
