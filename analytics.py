"""
Supplementary analytics: funding-gap analysis and the cash-flow event
calendar. Both operate on a projected frame produced by forecasting.py,
scenario_engine.py or stress_engine.py (any frame with `date`,
`projected_closing_cash` and `projected_buffer` columns).
"""

import pandas as pd

import config


def funding_gap_analysis(frame: pd.DataFrame) -> dict:
    """If projected cash ever falls below the required buffer, compute the
    shortfall start date, peak funding requirement and duration below
    buffer. Mirrors the "Funding Gap Analysis" spec (Step 9)."""
    below = frame["projected_closing_cash"] < frame["projected_buffer"]

    if not below.any():
        return {
            "has_shortfall": False,
            "shortfall_start_date": None,
            "peak_funding_requirement": 0.0,
            "peak_funding_date": None,
            "duration_below_buffer_days": 0,
        }

    gap = (frame["projected_buffer"] - frame["projected_closing_cash"]).clip(lower=0)
    first_idx = below.idxmax()
    peak_idx = gap.idxmax()

    return {
        "has_shortfall": True,
        "shortfall_start_date": str(frame.loc[first_idx, "date"]),
        "peak_funding_requirement": round(float(gap.max()), 2),
        "peak_funding_date": str(frame.loc[peak_idx, "date"]),
        "duration_below_buffer_days": int(below.sum()),
    }


# Categories treated as "calendar events" and the minimum size (in $M) for
# an occurrence to be surfaced on the cash-flow calendar.
_CALENDAR_CATEGORIES = {
    "debt_maturities": {"label": "Debt Maturity", "kind": "outflow", "min_amount": 5},
    "salary_payments": {"label": "Salary Payments", "kind": "outflow", "min_amount": 5},
    "tax_payments": {"label": "Tax Payment", "kind": "outflow", "min_amount": 5},
    "vendor_payments": {"label": "Large Vendor Obligation", "kind": "outflow", "min_amount": 9},
    "asset_sales": {"label": "Expected Asset Sale Inflow", "kind": "inflow", "min_amount": 10},
    "customer_deposits": {"label": "Large Expected Deposit Inflow", "kind": "inflow", "min_amount": 32},
}


def calendar_events(frame: pd.DataFrame) -> list:
    """Extract major upcoming cash events from a category-level projected
    frame (must include the raw category columns, as build_forecast's frame
    does) for the calendar view."""
    events = []
    for col, meta in _CALENDAR_CATEGORIES.items():
        if col not in frame.columns:
            continue
        hits = frame[frame[col] >= meta["min_amount"]]
        for _, row in hits.iterrows():
            events.append({
                "date": str(row["date"]),
                "category": col,
                "label": meta["label"],
                "kind": meta["kind"],
                "amount": round(float(row[col]), 2),
            })
    events.sort(key=lambda e: (e["date"], -e["amount"]))
    return events


def concentration_summary(df: pd.DataFrame, last_n_days: int = 30) -> dict:
    """Share of total inflows/outflows contributed by each category over the
    trailing window, used to flag cash-flow concentration risk."""
    window = df.tail(last_n_days)
    inflow_total = window[config.INFLOW_COLUMNS].sum().sum()
    outflow_total = window[config.OUTFLOW_COLUMNS].sum().sum()

    inflow_share = {
        c: round(float(window[c].sum() / inflow_total), 4) if inflow_total else 0.0
        for c in config.INFLOW_COLUMNS
    }
    outflow_share = {
        c: round(float(window[c].sum() / outflow_total), 4) if outflow_total else 0.0
        for c in config.OUTFLOW_COLUMNS
    }
    return {"inflow_share": inflow_share, "outflow_share": outflow_share}
