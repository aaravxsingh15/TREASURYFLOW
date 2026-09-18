"""
TreasuryFlow configuration.

Central place for paths, currency formatting, simulation constants and the
predefined scenario / stress-test parameter sets used across the project.
"""

import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")
DB_DIR = os.path.join(BASE_DIR, "database")

CASHFLOWS_CSV = os.path.join(DATA_DIR, "cashflows.csv")
SCENARIOS_CSV = os.path.join(DATA_DIR, "scenarios.csv")
DB_PATH = os.path.join(DB_DIR, "treasury.db")

# All monetary figures in the dataset are expressed in USD millions ($M).
CURRENCY_SYMBOL = "$"
CURRENCY_UNIT = "M"

# Synthetic data generation window
DATA_START_DATE = "2023-01-01"
DATA_END_DATE = "2025-12-31"
RANDOM_SEED = 42

# Baseline treasury parameters used by generate_data.py
INITIAL_CASH = 620.0          # opening cash on day 1, $M
BASE_LIQUIDITY_BUFFER = 650.0  # minimum liquidity buffer base, $M
BUFFER_OUTFLOW_MULTIPLIER = 5.5  # buffer = BASE + multiplier * trailing 30d avg total outflow

# Forecast horizons offered in the UI (days)
FORECAST_HORIZONS = [7, 14, 30, 60]
DEFAULT_HORIZON = 30

# ---------------------------------------------------------------------------
# Scenario engine presets
# ---------------------------------------------------------------------------
# Each value is a percentage adjustment applied to the forecast baseline for
# that cash-flow driver. Positive = increase, negative = decrease.
SCENARIOS = {
    "BASE_CASE": {
        "label": "Base Case",
        "description": "Normal operating conditions; forecast is left unadjusted.",
        "customer_withdrawals_pct": 0,
        "customer_deposits_pct": 0,
        "loan_repayments_pct": 0,
        "loan_disbursements_pct": 0,
        "market_outflows_pct": 0,
        "market_inflows_pct": 0,
        "debt_maturities_pct": 0,
        "interest_income_pct": 0,
        "asset_sales_pct": 0,
    },
    "MILD_STRESS": {
        "label": "Mild Stress",
        "description": "Modest deposit outflow and softer funding markets.",
        "customer_withdrawals_pct": 15,
        "customer_deposits_pct": -10,
        "loan_repayments_pct": -5,
        "loan_disbursements_pct": 0,
        "market_outflows_pct": 20,
        "market_inflows_pct": -10,
        "debt_maturities_pct": 0,
        "interest_income_pct": -5,
        "asset_sales_pct": -20,
    },
    "SEVERE_STRESS": {
        "label": "Severe Stress",
        "description": "Sharp deposit run, frozen funding markets and reduced asset-sale liquidity.",
        "customer_withdrawals_pct": 35,
        "customer_deposits_pct": -20,
        "loan_repayments_pct": -15,
        "loan_disbursements_pct": 0,
        "market_outflows_pct": 50,
        "market_inflows_pct": -30,
        "debt_maturities_pct": 10,
        "interest_income_pct": -10,
        "asset_sales_pct": -60,
    },
}

CUSTOM_SCENARIO_DEFAULTS = dict(SCENARIOS["BASE_CASE"])

# ---------------------------------------------------------------------------
# Stress-test engine presets
# ---------------------------------------------------------------------------
STRESS_TESTS = {
    "DEPOSIT_RUN": {
        "label": "Deposit Run",
        "description": "Sudden, sustained surge in customer withdrawals paired with weak new deposits.",
        "customer_withdrawals_pct": 45,
        "customer_deposits_pct": -30,
        "loan_repayments_pct": 0,
        "loan_disbursements_pct": 0,
        "market_outflows_pct": 0,
        "market_inflows_pct": 0,
        "debt_maturities_pct": 0,
        "interest_income_pct": 0,
        "asset_sales_pct": 0,
        "one_off_shock": 0,
    },
    "MARKET_SHOCK": {
        "label": "Market Shock",
        "description": "Wholesale funding markets seize up; market outflows spike and inflows dry up.",
        "customer_withdrawals_pct": 5,
        "customer_deposits_pct": -5,
        "loan_repayments_pct": 0,
        "loan_disbursements_pct": 0,
        "market_outflows_pct": 70,
        "market_inflows_pct": -45,
        "debt_maturities_pct": 0,
        "interest_income_pct": 0,
        "asset_sales_pct": -40,
        "one_off_shock": 0,
    },
    "LARGE_DEBT_MATURITY": {
        "label": "Large Debt Maturity",
        "description": "An unusually large, concentrated debt maturity falls due mid-horizon.",
        "customer_withdrawals_pct": 0,
        "customer_deposits_pct": 0,
        "loan_repayments_pct": 0,
        "loan_disbursements_pct": 0,
        "market_outflows_pct": 0,
        "market_inflows_pct": 0,
        "debt_maturities_pct": 0,
        "interest_income_pct": 0,
        "asset_sales_pct": 0,
        "one_off_shock": 180.0,
    },
    "COMBINED_STRESS": {
        "label": "Combined Stress",
        "description": "Deposit run, market shock and a large maturity all hit at once.",
        "customer_withdrawals_pct": 40,
        "customer_deposits_pct": -25,
        "loan_repayments_pct": -10,
        "loan_disbursements_pct": 0,
        "market_outflows_pct": 60,
        "market_inflows_pct": -35,
        "debt_maturities_pct": 15,
        "interest_income_pct": -10,
        "asset_sales_pct": -30,
        "one_off_shock": 120.0,
    },
    "OPERATIONAL_PAYMENT_SPIKE": {
        "label": "Operational Payment Spike",
        "description": "A one-off operational failure triggers duplicate/erroneous vendor and payment outflows.",
        "customer_withdrawals_pct": 0,
        "customer_deposits_pct": 0,
        "loan_repayments_pct": 0,
        "loan_disbursements_pct": 0,
        "market_outflows_pct": 10,
        "market_inflows_pct": 0,
        "debt_maturities_pct": 0,
        "interest_income_pct": 0,
        "asset_sales_pct": 0,
        "one_off_shock": 65.0,
    },
}

INFLOW_COLUMNS = [
    "customer_deposits",
    "loan_repayments",
    "interest_income",
    "fee_income",
    "market_inflows",
    "asset_sales",
    "other_inflows",
]

OUTFLOW_COLUMNS = [
    "customer_withdrawals",
    "loan_disbursements",
    "vendor_payments",
    "salary_payments",
    "interest_expense",
    "debt_maturities",
    "market_outflows",
    "tax_payments",
    "other_outflows",
]

ALL_FLOW_COLUMNS = INFLOW_COLUMNS + OUTFLOW_COLUMNS
