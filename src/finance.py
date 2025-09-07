from __future__ import annotations
from typing import Dict, List, Any, Tuple
import pandas as pd
import numpy as np
from datetime import datetime, timedelta

DEFAULT_BUDGETS: Dict[str, float] = {
    "Rent": 15000,
    "Groceries": 8000,
    "Dining": 3000,
    "Transport": 3000,
    "Fuel": 4000,
    "Shopping": 3000,
    "Utilities": 2500,
    "Healthcare": 1500,
    "Subscriptions": 800,
    "Education": 2000,
    "Entertainment": 1500,
    "Fees": 300,
    "Other": 2000,
}

def normalize_transactions(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    # Try to detect essential columns
    cols = {c.lower(): c for c in df.columns}
    # Date
    date_col = next((cols[c] for c in cols if c in ["date","txn date","transaction date","posted date"]), None)
    if date_col is None:
        raise ValueError("Could not detect a Date column. Please ensure your CSV has a 'Date' column.")
    df["Date"] = pd.to_datetime(df[date_col], errors="coerce")
    # Description
    desc_col = next((cols[c] for c in cols if c in ["description","narration","details","merchant"]), None)
    if desc_col is None:
        raise ValueError("Could not detect a Description column. Please ensure your CSV has 'Description'.")
    df["Description"] = df[desc_col].astype(str)
    # Amount
    # We try common patterns: Amount, Debit, Credit, Withdrawal, Deposit
    amt_col = cols.get("amount")
    if amt_col is not None:
        df["Amount"] = pd.to_numeric(df[amt_col], errors="coerce")
        # If there's a Type column, adjust sign accordingly
        type_col = next((cols[c] for c in cols if c in ["type","dr/cr","debit/credit"]), None)
        if type_col is not None:
            t = df[type_col].astype(str).str.upper()
            # Debits negative, credits positive
            df.loc[t.str.contains("DEBIT|DR"), "Amount"] = -df.loc[t.str.contains("DEBIT|DR"), "Amount"].abs()
            df.loc[t.str.contains("CREDIT|CR"), "Amount"] = df.loc[t.str.contains("CREDIT|CR"), "Amount"].abs()
    else:
        # Separate debit/credit columns
        debit_col = next((cols[c] for c in cols if c in ["debit","withdrawal"]), None)
        credit_col = next((cols[c] for c in cols if c in ["credit","deposit"]), None)
        if debit_col is None and credit_col is None:
            raise ValueError("Could not detect Amount/ Debit/ Credit columns.")
        df["Amount"] = 0.0
        if debit_col is not None:
            df["Amount"] -= pd.to_numeric(df[debit_col], errors="coerce").fillna(0).abs()
        if credit_col is not None:
            df["Amount"] += pd.to_numeric(df[credit_col], errors="coerce").fillna(0).abs()

    df = df[["Date","Description","Amount"]].dropna(subset=["Date"]).sort_values("Date").reset_index(drop=True)
    df["Category"] = "UNCATEGORIZED"
    return df

def aggregate_by_category(df: pd.DataFrame) -> pd.DataFrame:
    agg = df.groupby("Category", dropna=False)["Amount"].sum().reset_index()
    agg = agg.sort_values("Amount")
    return agg

def monthly_cashflow(df: pd.DataFrame) -> pd.DataFrame:
    tmp = df.copy()
    tmp["YearMonth"] = tmp["Date"].dt.to_period("M").dt.to_timestamp()
    cf = tmp.groupby("YearMonth")["Amount"].sum().reset_index().sort_values("YearMonth")
    return cf

def budget_status(df: pd.DataFrame, budgets: Dict[str, float]) -> pd.DataFrame:
    spend = df[df["Amount"] < 0].copy()
    spend["Spending"] = spend["Amount"].abs()
    cat_spend = spend.groupby("Category")["Spending"].sum().reset_index()
    cat_spend["Budget"] = cat_spend["Category"].map(lambda c: float(budgets.get(c, 0)))
    cat_spend["Delta"] = cat_spend["Budget"] - cat_spend["Spending"]
    return cat_spend.sort_values("Delta")

def detect_recurring(df: pd.DataFrame, min_occurrences: int = 3) -> pd.DataFrame:
    # naive: repeating merchant text
    desc_counts = df["Description"].str.lower().value_counts()
    common = desc_counts[desc_counts >= min_occurrences].index.tolist()
    rec = df[df["Description"].str.lower().isin(common)].copy()
    return rec.sort_values(["Description","Date"])

def sip_projection(
    current_savings: float,
    monthly_contribution: float,
    target_amount: float,
    annual_growth_rate: float = 6.0
) -> dict:
    # Simple monthly compounding projection until target reached.
    months = 0
    balance = current_savings
    monthly_rate = annual_growth_rate / 100 / 12
    history = []
    while balance < target_amount and months < 600:  # hard cap 50 years
        months += 1
        balance = balance * (1 + monthly_rate) + monthly_contribution
        history.append(balance)
    import pandas as pd
    eta = (pd.Timestamp.today() + pd.offsets.MonthBegin(months)).date() if months > 0 else pd.Timestamp.today().date()
    return {
        "months_needed": months,
        "eta_date": str(eta),
        "final_balance": float(balance),
        "history": history,
    }
