"""
SQLite persistence layer for TreasuryFlow.

Stores the daily cash-flow history and a run log of every forecast,
scenario and stress-test simulation executed through the web app, so past
runs can be reviewed later.
"""

import json
import os
import sqlite3
from datetime import datetime, timezone

import config


def get_connection():
    os.makedirs(config.DB_DIR, exist_ok=True)
    conn = sqlite3.connect(config.DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_connection()
    cur = conn.cursor()

    cur.execute("""
        CREATE TABLE IF NOT EXISTS cashflows (
            date TEXT PRIMARY KEY,
            opening_cash REAL,
            closing_cash REAL,
            total_inflows REAL,
            total_outflows REAL,
            net_cash_flow REAL,
            minimum_liquidity_buffer REAL
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS forecasts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            created_at TEXT,
            horizon_days INTEGER,
            method TEXT,
            projected_closing_cash_end REAL,
            lowest_projected_cash REAL,
            projected_funding_gap REAL
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS scenarios (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            created_at TEXT,
            scenario_key TEXT,
            horizon_days INTEGER,
            params_json TEXT,
            lowest_projected_cash REAL,
            projected_funding_gap REAL
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS stress_results (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            created_at TEXT,
            stress_key TEXT,
            horizon_days INTEGER,
            lowest_cash_balance REAL,
            days_below_buffer INTEGER,
            max_funding_gap REAL,
            first_breach_date TEXT,
            required_emergency_funding REAL
        )
    """)

    conn.commit()
    conn.close()


def _now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def sync_cashflows(df):
    conn = get_connection()
    cur = conn.cursor()
    rows = df[[
        "date", "opening_cash", "closing_cash", "total_inflows",
        "total_outflows", "net_cash_flow", "minimum_liquidity_buffer",
    ]].values.tolist()
    cur.executemany(
        """INSERT INTO cashflows (date, opening_cash, closing_cash, total_inflows,
                                   total_outflows, net_cash_flow, minimum_liquidity_buffer)
           VALUES (?, ?, ?, ?, ?, ?, ?)
           ON CONFLICT(date) DO UPDATE SET
                opening_cash=excluded.opening_cash,
                closing_cash=excluded.closing_cash,
                total_inflows=excluded.total_inflows,
                total_outflows=excluded.total_outflows,
                net_cash_flow=excluded.net_cash_flow,
                minimum_liquidity_buffer=excluded.minimum_liquidity_buffer
        """,
        rows,
    )
    conn.commit()
    conn.close()


def log_forecast(horizon_days, method, projected_closing_cash_end, lowest_projected_cash, projected_funding_gap):
    conn = get_connection()
    conn.execute(
        """INSERT INTO forecasts (created_at, horizon_days, method, projected_closing_cash_end,
                                   lowest_projected_cash, projected_funding_gap)
           VALUES (?, ?, ?, ?, ?, ?)""",
        (_now(), horizon_days, method, projected_closing_cash_end, lowest_projected_cash, projected_funding_gap),
    )
    conn.commit()
    conn.close()


def log_scenario(scenario_key, horizon_days, params, lowest_projected_cash, projected_funding_gap):
    conn = get_connection()
    conn.execute(
        """INSERT INTO scenarios (created_at, scenario_key, horizon_days, params_json,
                                   lowest_projected_cash, projected_funding_gap)
           VALUES (?, ?, ?, ?, ?, ?)""",
        (_now(), scenario_key, horizon_days, json.dumps(params), lowest_projected_cash, projected_funding_gap),
    )
    conn.commit()
    conn.close()


def log_stress_result(stress_key, horizon_days, lowest_cash_balance, days_below_buffer,
                       max_funding_gap, first_breach_date, required_emergency_funding):
    conn = get_connection()
    conn.execute(
        """INSERT INTO stress_results (created_at, stress_key, horizon_days, lowest_cash_balance,
                                        days_below_buffer, max_funding_gap, first_breach_date,
                                        required_emergency_funding)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
        (_now(), stress_key, horizon_days, lowest_cash_balance, days_below_buffer,
         max_funding_gap, first_breach_date, required_emergency_funding),
    )
    conn.commit()
    conn.close()


def recent_runs(limit=15):
    conn = get_connection()
    forecasts = [dict(r) for r in conn.execute(
        "SELECT * FROM forecasts ORDER BY id DESC LIMIT ?", (limit,)).fetchall()]
    scenarios = [dict(r) for r in conn.execute(
        "SELECT * FROM scenarios ORDER BY id DESC LIMIT ?", (limit,)).fetchall()]
    stress_results = [dict(r) for r in conn.execute(
        "SELECT * FROM stress_results ORDER BY id DESC LIMIT ?", (limit,)).fetchall()]
    conn.close()
    return {"forecasts": forecasts, "scenarios": scenarios, "stress_results": stress_results}
