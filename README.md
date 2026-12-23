# TreasuryFlow

**Liquidity & Cash-Flow Stress Simulation Platform**

TreasuryFlow is an independent educational project inspired by common treasury and liquidity-management challenges
in banking. It is not affiliated with, endorsed by, or built using proprietary information from any financial institution. All data
used is synthetically generated for demonstration purposes.

---

## Overview

TreasuryFlow simulates the daily workflow of a bank treasury function: tracking cash inflows and outflows across
customer, lending, market and operational activity; projecting the forward cash position; and stress-testing that
projection against adverse funding conditions. The core output of the platform is a **simulated liquidity position
over time** — historical, forecast, and shocked — surfaced through an interactive treasury dashboard.

It answers:

- *What will the cash position look like over the next 30 days?*
- *On which day could liquidity fall below the required buffer?*
- *How does the liquidity position change under stress?*
- *How much additional funding would be required in a severe scenario?*

## Problem Statement

Treasury teams need to know, every day, whether they will have enough cash to meet obligations over the coming
weeks — and how much that position could deteriorate under stress. Misjudging this risks breaching liquidity
buffers or scrambling for emergency funding under pressure. TreasuryFlow demonstrates, at a simplified/educational
scale, the analytics that support that judgment: cash-flow modelling, forecasting, scenario analysis and stress
testing.

## Business Use Case

- Daily monitoring of cash position against a minimum liquidity buffer
- Forward-looking cash-flow forecasting to anticipate shortfalls before they occur
- Scenario comparison (Base Case / Mild Stress / Severe Stress / Custom) for funding and liquidity planning
- Stress testing to quantify potential emergency funding needs under adverse conditions
- Funding-gap analysis identifying shortfall start date, peak requirement and duration

## Architecture

Flask web application over a Pandas/NumPy cash-flow engine, with SQLite persistence of simulation history.

```
Browser (Chart.js / Plotly.js)
        │
        ▼
Flask app (app.py) ── routes + JSON APIs
        │
        ├── liquidity_engine.py   → core cash-flow & liquidity metrics
        ├── forecasting.py        → Holt-Winters category-level forecast
        ├── scenario_engine.py    → percentage-shock scenario application
        ├── stress_engine.py      → predefined stress tests
        ├── analytics.py          → funding-gap analysis, event calendar
        └── database.py           → SQLite persistence (SQLite: treasury.db)
                │
                ▼
        data/cashflows.csv (synthetic, generate_data.py)
```

## Synthetic Data

`generate_data.py` produces ~3 years (2023–2025) of daily synthetic treasury cash-flow data across 16 categories
(customer deposits/withdrawals, loan repayments/disbursements, interest income/expense, fee income, market
inflows/outflows, asset sales, debt maturities, salary payments, tax payments, and other flows), plus opening/closing
cash and a minimum liquidity buffer. Patterns are deliberately non-smooth and realistic:

- Weekday effects — retail/commercial activity drops sharply on weekends
- Salary payments concentrated on the last business day of each month
- Debt maturities concentrated around quarter-ends, with sparse smaller maturities elsewhere
- Quarterly tax payments (15 Mar / Jun / Sep / Dec)
- Sparse, lumpy asset-sale inflows
- Seasonal deposit/withdrawal cycles and volatile, log-normal market flows

All figures are expressed in **$M** and are entirely synthetic — no real or proprietary data is used.

## Cash-Flow Engine

`liquidity_engine.py` computes, for every day:

- `total_inflows`, `total_outflows`, `net_cash_flow`, `cumulative_cash_flow`
- `closing_cash = opening_cash + net_cash_flow`
- `liquidity_surplus = closing_cash - minimum_liquidity_buffer`
- `liquidity_gap = abs(liquidity_surplus)` when the surplus is negative
- `buffer_coverage_ratio = closing_cash / minimum_liquidity_buffer`
- `liquidity_runway_days` — days of cash left at the trailing 30-day average net burn rate

## Forecasting

`forecasting.py` forecasts each of the 16 cash-flow categories independently using **Holt-Winters exponential
smoothing** with weekly seasonality (`statsmodels`), automatically falling back to a transparent **weekday-seasonal
moving-average** method when a series can't be reliably fit (e.g. too little history). Category forecasts roll up
into projected total inflows, outflows, net cash flow, closing cash and buffer coverage across **7 / 14 / 30 / 60**
day horizons.

## Scenario Engine

`scenario_engine.py` applies percentage shocks to specific cash-flow drivers — customer withdrawals, deposits, loan
repayments/disbursements, market inflows/outflows, debt maturities, interest income, and asset sales — on top of the
category-level forecast, and compares the shocked projection against the unadjusted baseline.

| Scenario | Withdrawals | Deposits | Market Outflows | Asset Sales |
|---|---|---|---|---|
| Base Case | 0% | 0% | 0% | 0% |
| Mild Stress | +15% | -10% | +20% | -20% |
| Severe Stress | +35% | -20% | +50% | -60% |
| Custom | user-defined via what-if sliders | | | |

The **Scenarios** page provides live what-if controls (initial cash balance, liquidity buffer requirement,
withdrawal growth, deposit change, loan repayments/disbursements, debt maturities, market stress) that re-run the
projection instantly via an AJAX call to `/api/scenario`, and shows Baseline vs. Scenario side by side.

## Stress Testing

`stress_engine.py` runs five predefined stress tests through the scenario engine:

1. **Deposit Run** — sudden, sustained surge in withdrawals with weak new deposits
2. **Market Shock** — wholesale funding markets seize up
3. **Large Debt Maturity** — an unusually large, concentrated maturity falls due mid-horizon
4. **Combined Stress** — deposit run, market shock and a large maturity together
5. **Operational Payment Spike** — a one-off operational failure triggers erroneous payment outflows

Each reports: **lowest cash balance, days below buffer, maximum funding gap, day of first buffer breach, and
required emergency funding** (peak funding gap plus a 10% margin of safety).

> **This is an educational simulation, not regulatory-grade stress testing.** It does not implement any formal
> liquidity framework (e.g. Basel LCR/NSFR, ILAAP/ICAAP).

## Funding Gap Analysis

`analytics.py` identifies, whenever projected cash falls below the required buffer: the shortfall start date, the
peak funding requirement and its date, and the duration below buffer — the core inputs to a contingency funding
decision.

## Dashboard

The **Dashboard** page surfaces KPI cards (current cash position, minimum required buffer, liquidity surplus,
horizon-projected cash position, lowest projected balance, largest historical daily outflow, projected funding gap,
liquidity runway, buffer coverage ratio) alongside:

- Historical & projected cash balance (vs. buffer)
- Daily inflows vs. outflows
- Cumulative net cash flow
- Funding-gap timeline
- Cash-flow category breakdown
- Cash-flow waterfall (Plotly)

The **Forecast** page adds a projected-metrics chart, buffer-coverage chart, funding-gap panel, a cash-flow event
calendar (upcoming debt maturities, salary/tax payments, large vendor obligations, expected inflows), and the full
forecast table. The **Cash Flows** page provides a paginated ledger with inflow/outflow concentration summaries.

## Technology Stack

Python · Pandas · NumPy · SciPy · Statsmodels · Flask · SQLite · Chart.js · Plotly.js · HTML/CSS/JavaScript

## Installation

```bash
git clone https://github.com/aaravxsingh15/TREASURYFLOW.git
cd TREASURYFLOW
pip install -r requirements.txt
python generate_data.py
```

## How to Run

```bash
python app.py
```

Then open **http://localhost:8523**. The app auto-generates the synthetic dataset and initializes the SQLite
database (`database/treasury.db`) on first run if they don't already exist.

## Project Structure

```
treasuryflow/
├── app.py                  # Flask routes, JSON APIs, page rendering
├── config.py                # Paths, constants, scenario/stress presets
├── generate_data.py         # Synthetic daily treasury data generator
├── forecasting.py           # Holt-Winters category-level forecasting
├── liquidity_engine.py      # Core cash-flow & liquidity metrics
├── scenario_engine.py       # Percentage-shock scenario application
├── stress_engine.py         # Predefined stress tests
├── analytics.py             # Funding-gap analysis, event calendar
├── database.py               # SQLite persistence layer
├── requirements.txt
├── data/
│   ├── cashflows.csv         # Generated synthetic daily cash-flow data
│   └── scenarios.csv         # Scenario preset reference table
├── database/
│   └── treasury.db           # SQLite database (created at runtime)
├── templates/
│   ├── base.html, dashboard.html, forecast.html
│   ├── cashflows.html, scenarios.html, stress_test.html, about.html
└── static/
    ├── css/style.css
    └── js/dashboard.js, scenarios.js, stress.js
```

## Limitations

- All data is synthetic; patterns are illustrative, not calibrated to any real institution
- Forecasting and stress methodology are simplified for transparency/education, not regulatory compliance
- No intraday liquidity, multi-currency, or FX modelling
- Single-entity view; no group/subsidiary consolidation
- Holt-Winters forecasts are refit per request (cached per horizon in-process) rather than persisted/retrained on a schedule

## Future Improvements

- Multi-currency cash-flow modelling and FX stress
- Monte Carlo simulation of liquidity paths instead of a single-path forecast
- User-uploadable cash-flow data for custom analysis
- Configurable, savable scenario/stress presets per user
- Authentication and multi-user simulation history

## Disclaimer

TreasuryFlow is an independent educational project inspired by common treasury and liquidity-management challenges
in banking. It is not affiliated with, endorsed by, or built using proprietary information from any financial institution.

---

## Resume Bullets

- Built TreasuryFlow, a Python/Flask liquidity analytics platform simulating bank treasury cash-flow forecasting,
  scenario analysis and stress testing across 16 cash-flow categories and 3 years of synthetic daily data.
- Implemented Holt-Winters cash-flow forecasting, a percentage-shock scenario engine and five liquidity stress
  tests with funding-gap analysis, visualized via an interactive Chart.js/Plotly.js treasury dashboard.
