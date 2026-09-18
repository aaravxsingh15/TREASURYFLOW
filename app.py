"""
TreasuryFlow — Liquidity & Cash-Flow Stress Simulation Platform.

Flask web application tying together the cash-flow engine, forecasting
module, scenario engine and stress-test engine into a treasury dashboard.

Educational portfolio project. Not affiliated with, endorsed by, or built
using proprietary information from Barclays or any other institution. All
data is synthetically generated.
"""

import math
import os

import pandas as pd
from flask import Flask, jsonify, render_template, request

import analytics
import config
import database
import forecasting
import generate_data
import liquidity_engine
import scenario_engine
import stress_engine

app = Flask(__name__)

# Simple in-process caches. The underlying dataset only changes when
# generate_data.py is re-run, so caching per-horizon category forecasts
# avoids refitting 16 Holt-Winters models on every page/request.
_DATA_CACHE = {"df": None}
_FORECAST_CACHE = {}


def get_data() -> pd.DataFrame:
    if _DATA_CACHE["df"] is None:
        if not os.path.exists(config.CASHFLOWS_CSV):
            generate_data.main()
        _DATA_CACHE["df"] = pd.read_csv(config.CASHFLOWS_CSV)
    return _DATA_CACHE["df"]


def get_history():
    return liquidity_engine.add_core_metrics(get_data())


def get_cached_category_forecast(horizon: int):
    if horizon not in _FORECAST_CACHE:
        _FORECAST_CACHE[horizon] = forecasting.forecast_categories(get_data(), horizon)
    return _FORECAST_CACHE[horizon]


def get_forecast(horizon: int):
    cached = get_cached_category_forecast(horizon)
    return forecasting.build_forecast_from_categories(cached)


def _json_safe(value):
    """Non-finite floats (inf/-inf/nan) serialize to invalid JSON tokens via
    Flask's |tojson filter, which breaks JSON.parse in the browser. Convert
    them to None before embedding records as inline JSON."""
    if isinstance(value, float) and (math.isinf(value) or math.isnan(value)):
        return None
    return value


def json_safe_records(records: list) -> list:
    return [{k: _json_safe(v) for k, v in row.items()} for row in records]


@app.context_processor
def inject_globals():
    return {
        "currency_symbol": config.CURRENCY_SYMBOL,
        "currency_unit": config.CURRENCY_UNIT,
        "forecast_horizons": config.FORECAST_HORIZONS,
        "scenario_keys": list(config.SCENARIOS.keys()),
        "stress_keys": list(config.STRESS_TESTS.items()),
    }


@app.route("/")
def index():
    return dashboard()


@app.route("/dashboard")
def dashboard():
    hist = get_history()
    horizon = int(request.args.get("horizon", config.DEFAULT_HORIZON))
    fc = get_forecast(horizon)
    kpis = liquidity_engine.compute_kpis(hist, fc["frame"])
    breakdown = liquidity_engine.category_breakdown(hist, last_n_days=30)
    waterfall = liquidity_engine.waterfall_data(hist, last_n_days=30)
    fg = analytics.funding_gap_analysis(fc["frame"])

    return render_template(
        "dashboard.html",
        kpis=kpis,
        breakdown=breakdown,
        waterfall=waterfall,
        funding_gap=fg,
        horizon=horizon,
        history_tail=json_safe_records(hist.tail(180).to_dict(orient="records")),
        forecast_records=json_safe_records(fc["frame"].to_dict(orient="records")),
    )


@app.route("/forecast")
def forecast_page():
    horizon = int(request.args.get("horizon", config.DEFAULT_HORIZON))
    fc = get_forecast(horizon)
    hist = get_history()
    fg = analytics.funding_gap_analysis(fc["frame"])
    calendar = analytics.calendar_events(fc["frame"])

    return render_template(
        "forecast.html",
        horizon=horizon,
        methods=fc["methods"],
        forecast_records=json_safe_records(fc["frame"].to_dict(orient="records")),
        history_tail=json_safe_records(hist.tail(60).to_dict(orient="records")),
        funding_gap=fg,
        calendar=calendar,
    )


@app.route("/api/forecast")
def api_forecast():
    horizon = int(request.args.get("horizon", config.DEFAULT_HORIZON))
    fc = get_forecast(horizon)
    fg = analytics.funding_gap_analysis(fc["frame"])
    database.log_forecast(
        horizon, fc["method_inflows"],
        float(fc["frame"]["projected_closing_cash"].iloc[-1]),
        float(fc["frame"]["projected_closing_cash"].min()),
        fg["peak_funding_requirement"],
    )
    return jsonify({
        "frame": fc["frame"].to_dict(orient="list"),
        "methods": fc["methods"],
        "funding_gap": fg,
    })


@app.route("/cashflows")
def cashflows_page():
    hist = get_history()
    page = int(request.args.get("page", 1))
    per_page = 30
    total_rows = len(hist)
    total_pages = max(1, (total_rows + per_page - 1) // per_page)
    page = min(max(page, 1), total_pages)

    start = total_rows - page * per_page
    end = total_rows - (page - 1) * per_page
    start = max(start, 0)
    rows = hist.iloc[start:end].iloc[::-1].to_dict(orient="records")

    concentration = analytics.concentration_summary(hist, last_n_days=30)

    return render_template(
        "cashflows.html",
        rows=rows,
        page=page,
        total_pages=total_pages,
        concentration=concentration,
    )


@app.route("/scenarios")
def scenarios_page():
    horizon = int(request.args.get("horizon", config.DEFAULT_HORIZON))
    scenario_key = request.args.get("scenario", "BASE_CASE")

    cached = get_cached_category_forecast(horizon)
    result = scenario_engine.apply_scenario(get_data(), scenario_key, horizon, cached_forecast=cached)
    comparison = scenario_engine.compare_to_baseline(result)
    fg = analytics.funding_gap_analysis(result["frame"])
    hist = get_history()

    return render_template(
        "scenarios.html",
        horizon=horizon,
        scenario_key=scenario_key,
        scenarios=config.SCENARIOS,
        params=result["params"],
        comparison=comparison,
        funding_gap=fg,
        scenario_frame=result["frame"].to_dict(orient="records"),
        current_cash=float(hist["closing_cash"].iloc[-1]),
        current_buffer=float(hist["minimum_liquidity_buffer"].iloc[-1]),
    )


@app.route("/api/scenario", methods=["POST"])
def api_scenario():
    payload = request.get_json(force=True)
    horizon = int(payload.get("horizon", config.DEFAULT_HORIZON))
    scenario_key = payload.get("scenario_key", "BASE_CASE")
    overrides = payload.get("overrides") or {}
    initial_cash_override = payload.get("initial_cash")
    buffer_override = payload.get("buffer")

    cached = get_cached_category_forecast(horizon)
    result = scenario_engine.apply_scenario(
        get_data(), scenario_key, horizon, overrides=overrides,
        initial_cash_override=initial_cash_override, buffer_override=buffer_override,
        cached_forecast=cached,
    )
    fg = analytics.funding_gap_analysis(result["frame"])

    database.log_scenario(
        scenario_key, horizon, result["params"],
        float(result["frame"]["projected_closing_cash"].min()),
        fg["peak_funding_requirement"],
    )

    return jsonify({
        "params": result["params"],
        "comparison": scenario_engine.compare_to_baseline(result),
        "funding_gap": fg,
    })


@app.route("/stress-test")
def stress_test_page():
    horizon = int(request.args.get("horizon", config.DEFAULT_HORIZON))
    stress_key = request.args.get("stress", "COMBINED_STRESS")

    cached = get_cached_category_forecast(horizon)
    result = stress_engine.run_stress_test(get_data(), stress_key, horizon, cached_forecast=cached)
    all_results = stress_engine.run_all_stress_tests(get_data(), horizon)

    return render_template(
        "stress_test.html",
        horizon=horizon,
        stress_key=stress_key,
        stress_tests=config.STRESS_TESTS,
        result=result,
        all_results=all_results,
        comparison=scenario_engine.compare_to_baseline(result),
    )


@app.route("/api/stress-test", methods=["POST"])
def api_stress_test():
    payload = request.get_json(force=True)
    horizon = int(payload.get("horizon", config.DEFAULT_HORIZON))
    stress_key = payload.get("stress_key", "COMBINED_STRESS")
    overrides = payload.get("overrides") or {}

    cached = get_cached_category_forecast(horizon)
    result = stress_engine.run_stress_test(get_data(), stress_key, horizon, overrides=overrides, cached_forecast=cached)

    database.log_stress_result(
        stress_key, horizon, result["lowest_cash_balance"], result["days_below_buffer"],
        result["max_funding_gap"], result["first_breach_date"], result["required_emergency_funding"],
    )

    return jsonify({
        "label": result["label"],
        "description": result["description"],
        "params": result["params"],
        "one_off_shock": result["one_off_shock"],
        "lowest_cash_balance": result["lowest_cash_balance"],
        "lowest_cash_date": result["lowest_cash_date"],
        "days_below_buffer": result["days_below_buffer"],
        "max_funding_gap": result["max_funding_gap"],
        "first_breach_date": result["first_breach_date"],
        "required_emergency_funding": result["required_emergency_funding"],
        "comparison": scenario_engine.compare_to_baseline(result),
    })


@app.route("/about")
def about_page():
    return render_template("about.html")


def bootstrap():
    os.makedirs(config.DATA_DIR, exist_ok=True)
    os.makedirs(config.DB_DIR, exist_ok=True)
    if not os.path.exists(config.CASHFLOWS_CSV):
        generate_data.main()
    database.init_db()
    database.sync_cashflows(get_history())


if __name__ == "__main__":
    bootstrap()
    port = int(os.environ.get("PORT", 8523))
    app.run(debug=True, host="0.0.0.0", port=port)
