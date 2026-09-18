"""
Forecasting module.

Projects daily total inflows and total outflows forward using Holt-Winters
exponential smoothing with weekly seasonality (statsmodels). If statsmodels
cannot fit the series (too little history, degenerate data, etc.) it falls
back to a simple, fully transparent weekday-seasonal moving-average method,
so the module always returns a result.
"""

import numpy as np
import pandas as pd

import config
import liquidity_engine

try:
    from statsmodels.tsa.holtwinters import ExponentialSmoothing
    _HAS_STATSMODELS = True
except ImportError:  # pragma: no cover - statsmodels is a listed dependency
    _HAS_STATSMODELS = False


def _weekday_seasonal_forecast(series: pd.Series, horizon: int) -> np.ndarray:
    """Fallback method: trailing 8-week average per weekday, blended with a
    short-term trend from the last 14 days."""
    s = series.reset_index(drop=True)
    n = len(s)
    weekday_of = lambda i: (i % 7)

    recent = s.tail(56) if n >= 56 else s
    recent_idx = np.arange(n - len(recent), n)
    weekday_avg = {}
    for wd in range(7):
        vals = [s.iloc[i] for i in recent_idx if weekday_of(i) == wd]
        weekday_avg[wd] = float(np.mean(vals)) if vals else float(s.mean())

    trend_window = min(14, n)
    trend = (s.tail(trend_window).mean() - s.tail(trend_window * 2).head(trend_window).mean()) / trend_window \
        if n >= trend_window * 2 else 0.0
    trend = np.clip(trend, -0.5, 0.5)

    forecast = np.empty(horizon)
    last_pos = n
    for h in range(horizon):
        wd = (last_pos + h) % 7
        forecast[h] = max(0.0, weekday_avg[wd] + trend * (h + 1))
    return forecast


def _holt_winters_forecast(series: pd.Series, horizon: int) -> np.ndarray:
    model = ExponentialSmoothing(
        series.values,
        trend="add",
        seasonal="add",
        seasonal_periods=7,
        damped_trend=True,
        initialization_method="estimated",
    )
    fit = model.fit(optimized=True)
    forecast = fit.forecast(horizon)
    return np.clip(forecast, 0, None)


def forecast_series(series: pd.Series, horizon: int) -> tuple[np.ndarray, str]:
    """Returns (forecast_array, method_used)."""
    if _HAS_STATSMODELS and len(series) >= 21:
        try:
            return _holt_winters_forecast(series, horizon), "Holt-Winters (weekly seasonality)"
        except Exception:
            pass
    return _weekday_seasonal_forecast(series, horizon), "Weekday-seasonal moving average (fallback)"


def forecast_categories(df: pd.DataFrame, horizon: int = config.DEFAULT_HORIZON) -> dict:
    """Forecast every individual cash-flow category column forward
    `horizon` days. Returns {column_name: np.ndarray} plus the methods used.
    Forecasting at category level (rather than just totals) is what lets the
    scenario/stress engines apply shocks to specific drivers such as
    customer_withdrawals or debt_maturities."""
    hist = liquidity_engine.add_core_metrics(df)
    category_forecasts = {}
    methods = {}
    for col in config.ALL_FLOW_COLUMNS:
        forecast, method = forecast_series(hist[col], horizon)
        category_forecasts[col] = forecast
        methods[col] = method
    return {"categories": category_forecasts, "methods": methods, "history": hist}


def build_forecast_from_categories(result: dict) -> dict:
    """Derive the aggregate projected inflows/outflows/net/closing-cash
    frame from an already-computed forecast_categories() result. Kept
    separate from build_forecast() so scenario_engine/stress_engine can
    reuse one category-level fit across several scenario runs instead of
    refitting every Holt-Winters model per run."""
    hist = result["history"]
    categories = result["categories"]
    horizon = len(next(iter(categories.values())))

    inflow_forecast = np.sum([categories[c] for c in config.INFLOW_COLUMNS], axis=0)
    outflow_forecast = np.sum([categories[c] for c in config.OUTFLOW_COLUMNS], axis=0)

    last_date = pd.to_datetime(hist["date"].iloc[-1])
    future_dates = pd.date_range(last_date + pd.Timedelta(days=1), periods=horizon, freq="D")

    last_buffer = float(hist["minimum_liquidity_buffer"].iloc[-1])
    last_closing = float(hist["closing_cash"].iloc[-1])

    net_flow = inflow_forecast - outflow_forecast
    closing_cash = last_closing + np.cumsum(net_flow)

    frame = pd.DataFrame({
        "date": future_dates.strftime("%Y-%m-%d"),
        "projected_inflows": np.round(inflow_forecast, 2),
        "projected_outflows": np.round(outflow_forecast, 2),
        "projected_net_cash_flow": np.round(net_flow, 2),
        "projected_closing_cash": np.round(closing_cash, 2),
        "projected_buffer": round(last_buffer, 2),
    })
    frame["projected_buffer_coverage"] = (frame["projected_closing_cash"] / frame["projected_buffer"]).round(3)
    for col in config.ALL_FLOW_COLUMNS:
        frame[col] = np.round(categories[col], 3)

    return {
        "frame": frame,
        "method_inflows": result["methods"]["customer_deposits"],
        "method_outflows": result["methods"]["customer_withdrawals"],
        "methods": result["methods"],
        "horizon": horizon,
        "last_closing_cash": last_closing,
        "last_buffer": last_buffer,
    }


def build_forecast(df: pd.DataFrame, horizon: int = config.DEFAULT_HORIZON) -> dict:
    """Forecast total inflows/outflows forward `horizon` days and derive the
    projected net cash flow, closing cash and buffer coverage.

    Returns a dict with a `frame` (pandas DataFrame) and `method` used.
    """
    result = forecast_categories(df, horizon)
    return build_forecast_from_categories(result)
