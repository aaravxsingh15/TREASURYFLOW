"""
Synthetic treasury cash-flow data generator for TreasuryFlow.

Produces ~3 years of daily data with realistic weekday, month-end,
quarter-end and seasonal patterns plus non-trivial volatility. This is
entirely synthetic data created for portfolio/education purposes and does
not represent any real institution's cash flows.

Run directly to (re)generate data/cashflows.csv:
    python generate_data.py
"""

import numpy as np
import pandas as pd

import config


def _weekday_factor(dates):
    # Mon=0 ... Sun=6. Weekends see much lighter retail/commercial activity.
    wd = dates.weekday
    factor = np.ones(len(dates))
    factor[wd == 5] = 0.35
    factor[wd == 6] = 0.25
    factor[wd == 4] = 1.10  # Friday slightly busier
    return factor


def _is_month_end_window(dates, window=3):
    # Flags the last `window` calendar days of each month (payroll clustering).
    month_end = dates + pd.offsets.MonthEnd(0)
    return (month_end - dates).days < window


def _is_last_business_day_of_month(dates):
    month_end = dates + pd.offsets.MonthEnd(0)
    flags = []
    for d, me in zip(dates, month_end):
        cursor = me
        while cursor.weekday() >= 5:
            cursor -= pd.Timedelta(days=1)
        flags.append(d == cursor)
    return np.array(flags)


def _seasonal_factor(dates, amplitude=0.12, phase_days=0):
    day_of_year = dates.dayofyear.values
    return 1 + amplitude * np.sin(2 * np.pi * (day_of_year + phase_days) / 365.25)


def generate_cashflows(start=config.DATA_START_DATE, end=config.DATA_END_DATE,
                        seed=config.RANDOM_SEED, initial_cash=config.INITIAL_CASH):
    rng = np.random.default_rng(seed)
    dates = pd.date_range(start=start, end=end, freq="D")
    n = len(dates)

    wd_factor = _weekday_factor(dates)
    month_end_window = _is_month_end_window(dates)
    last_bday = _is_last_business_day_of_month(dates)
    seasonal_deposits = _seasonal_factor(dates, amplitude=0.15, phase_days=60)
    seasonal_withdrawals = _seasonal_factor(dates, amplitude=0.10, phase_days=200)

    quarter_end = dates.is_quarter_end
    month_start = dates.day <= 2

    # ---------------- Inflows ----------------
    customer_deposits = (
        26.0 * wd_factor * seasonal_deposits
        + rng.normal(0, 2.8, n)
    )
    customer_deposits = np.clip(customer_deposits, 2, None)

    loan_repayments = (
        8.5 * wd_factor
        + np.where(month_end_window, 3.5, 0)
        + rng.normal(0, 1.3, n)
    )
    loan_repayments = np.clip(loan_repayments, 0.5, None)

    interest_income = np.where(month_start, rng.normal(9.0, 1.2, n), 0)
    interest_income = np.clip(interest_income, 0, None)

    fee_income = 5.6 * wd_factor + rng.normal(0, 0.6, n)
    fee_income = np.clip(fee_income, 0, None)

    market_inflows = rng.lognormal(mean=1.6, sigma=0.55, size=n) * wd_factor
    market_inflows = np.clip(market_inflows, 0, 40)

    asset_sale_event = rng.random(n) < 0.045
    asset_sales = np.where(asset_sale_event, rng.uniform(12, 55, n), 0)

    other_inflows = np.clip(rng.normal(3.0, 0.7, n), 0, None)

    # ---------------- Outflows ----------------
    customer_withdrawals = (
        25.0 * wd_factor * seasonal_withdrawals
        + np.where(month_end_window, 4.0, 0)
        + rng.normal(0, 2.9, n)
    )
    customer_withdrawals = np.clip(customer_withdrawals, 2, None)

    loan_disbursements = 9.5 * wd_factor + rng.normal(0, 1.6, n)
    loan_disbursements = np.clip(loan_disbursements, 0.5, None)

    vendor_payments = (
        3.8 * wd_factor
        + np.where((dates.day == 15) | (dates.day == 28), 5.0, 0)
        + rng.normal(0, 1.0, n)
    )
    vendor_payments = np.clip(vendor_payments, 0.3, None)

    salary_payments = np.where(last_bday, rng.normal(42.0, 3.0, n), 0)
    salary_payments = np.clip(salary_payments, 0, None)

    interest_expense = np.where(month_start, rng.normal(7.0, 1.0, n), 0)
    interest_expense = np.clip(interest_expense, 0, None)

    # Debt maturities: sparse, larger lumps concentrated around quarter-ends
    debt_maturity_event = quarter_end | (rng.random(n) < 0.01)
    debt_maturities = np.where(
        debt_maturity_event,
        rng.uniform(15, 70, n) * np.where(quarter_end, 1.6, 1.0),
        0,
    )

    market_outflows = rng.lognormal(mean=1.7, sigma=0.6, size=n) * wd_factor
    market_outflows = np.clip(market_outflows, 0, 45)

    tax_event = dates.day.isin([15]) & dates.month.isin([3, 6, 9, 12])
    tax_payments = np.where(tax_event, rng.uniform(20, 45, n), 0)

    other_outflows = np.clip(rng.normal(1.7, 0.7, n), 0, None)

    df = pd.DataFrame({
        "date": dates,
        "customer_deposits": customer_deposits.round(3),
        "loan_repayments": loan_repayments.round(3),
        "interest_income": interest_income.round(3),
        "fee_income": fee_income.round(3),
        "market_inflows": market_inflows.round(3),
        "asset_sales": asset_sales.round(3),
        "other_inflows": other_inflows.round(3),
        "customer_withdrawals": customer_withdrawals.round(3),
        "loan_disbursements": loan_disbursements.round(3),
        "vendor_payments": vendor_payments.round(3),
        "salary_payments": salary_payments.round(3),
        "interest_expense": interest_expense.round(3),
        "debt_maturities": debt_maturities.round(3),
        "market_outflows": market_outflows.round(3),
        "tax_payments": tax_payments.round(3),
        "other_outflows": other_outflows.round(3),
    })

    total_inflows = df[config.INFLOW_COLUMNS].sum(axis=1)
    total_outflows = df[config.OUTFLOW_COLUMNS].sum(axis=1)
    net_cash_flow = total_inflows - total_outflows

    opening_cash = np.empty(n)
    closing_cash = np.empty(n)
    opening_cash[0] = initial_cash
    closing_cash[0] = opening_cash[0] + net_cash_flow.iloc[0]
    for i in range(1, n):
        opening_cash[i] = closing_cash[i - 1]
        closing_cash[i] = opening_cash[i] + net_cash_flow.iloc[i]

    df.insert(1, "opening_cash", opening_cash.round(3))
    df["net_cash_flow"] = net_cash_flow.round(3)
    df["closing_cash"] = closing_cash.round(3)

    # Minimum liquidity buffer: slowly drifts with the book's growth trend,
    # roughly tracking a small multiple of average daily outflows.
    trailing_outflow_avg = total_outflows.rolling(30, min_periods=1).mean()
    buffer = config.BASE_LIQUIDITY_BUFFER + config.BUFFER_OUTFLOW_MULTIPLIER * trailing_outflow_avg
    df["minimum_liquidity_buffer"] = buffer.round(3)

    df["date"] = df["date"].dt.strftime("%Y-%m-%d")
    return df


def generate_scenarios_table():
    rows = []
    for key, params in config.SCENARIOS.items():
        row = {"scenario_key": key}
        row.update(params)
        rows.append(row)
    return pd.DataFrame(rows)


def main():
    import os
    os.makedirs(config.DATA_DIR, exist_ok=True)

    cashflows = generate_cashflows()
    cashflows.to_csv(config.CASHFLOWS_CSV, index=False)
    print(f"Wrote {len(cashflows)} rows to {config.CASHFLOWS_CSV}")

    scenarios = generate_scenarios_table()
    scenarios.to_csv(config.SCENARIOS_CSV, index=False)
    print(f"Wrote {len(scenarios)} scenario presets to {config.SCENARIOS_CSV}")

    # Sanity check: closing_cash must equal opening_cash + net_cash_flow everywhere.
    check = (cashflows["opening_cash"] + cashflows["net_cash_flow"] - cashflows["closing_cash"]).abs()
    assert check.max() < 1e-6, "Cash-flow identity failed consistency check"
    print("Consistency check passed: closing_cash == opening_cash + net_cash_flow")


if __name__ == "__main__":
    main()
