import os, io, json
import pandas as pd
import numpy as np
import streamlit as st
import plotly.express as px
from dotenv import load_dotenv

from src.finance import DEFAULT_BUDGETS
from src.utils import load_budgets, save_budgets
from src.agents_graph import run_pipeline, project_goal

load_dotenv()

st.set_page_config(page_title="FinAssist — Agentic Personal Finance", page_icon="💸", layout="wide")

st.title("💸 FinAssist — Agentic Personal Finance")
st.caption("Upload your transactions → agentic pipeline auto-categorizes, analyzes budgets, projects goals, and coaches you.")

# Sidebar — Budgets & Goals
with st.sidebar:
    st.header("FinAssist Settings")

    st.markdown("---")
    st.subheader("Budgets")
    budgets = load_budgets(DEFAULT_BUDGETS)
    bud_df = pd.DataFrame({"Category": list(budgets.keys()), "Budget": list(budgets.values())})
    bud_edit = st.data_editor(bud_df, key="budgets_editor", use_container_width=True, num_rows="dynamic")
    if st.button("Save Budgets"):
        new_budgets = {row["Category"]: float(row["Budget"]) for _, row in bud_edit.iterrows()}
        save_budgets(new_budgets)
        st.success("Budgets saved.")
        budgets = new_budgets

    st.markdown("---")
    st.subheader("Goals")
    with st.form("goal_form"):
        g_name = st.text_input("Goal name", value="Emergency Fund")
        g_current = st.number_input("Current savings", min_value=0.0, value=10000.0, step=1000.0)
        g_monthly = st.number_input("Monthly contribution", min_value=0.0, value=5000.0, step=500.0)
        g_target = st.number_input("Target amount", min_value=0.0, value=100000.0, step=5000.0)
        g_growth = st.number_input("Annual growth rate (%)", min_value=0.0, value=6.0, step=0.5)
        submitted = st.form_submit_button("Add/Update Goal")
    goals = []
    if submitted:
        goals.append(project_goal(g_name, g_current, g_monthly, g_target, g_growth))
        st.success(f"Goal '{g_name}' projected — ETA {goals[-1]['eta']} ({goals[-1]['months_needed']} months).")

# Main — Upload transactions
st.subheader("1) Upload Transactions CSV/Excel")
file = st.file_uploader("Upload a CSV or Excel bank statement", type=["csv","xlsx"])
sample_btn = st.button("Load Sample Data")
df = None

if file is not None:
    try:
        if file.name.endswith(".csv"):
            df = pd.read_csv(file)
        else:
            df = pd.read_excel(file)
        for col in df.select_dtypes(include=["datetime64[ns]"]).columns:
            df[col] = df[col].astype(str)
        st.success(f"Loaded {len(df)} rows from {file.name}")
        st.dataframe(df.head(10), use_container_width=True)
    except Exception as e:
        st.error(f"Failed to read file: {e}")
elif sample_btn:
    df = pd.read_csv("sample_data/transactions_sample.csv")
    st.info("Loaded sample data.")
    st.dataframe(df.head(10), use_container_width=True)

st.markdown("---")
st.subheader("2) Run Agentic Pipeline")
run = st.button("🚀 Run Analysis")
if run:
    if df is None or df.empty:
        st.warning("Please upload a file or load the sample data first.")
    else:
        with st.spinner("Running LangGraph pipeline..."):
            result = run_pipeline(df, budgets, goals)

        # Display any ingest or processing errors/warnings
        if "errors" in result and result["errors"]:
            st.error("\n".join(result["errors"]))

        tx = result.get("tx_df")
        if tx is not None and not tx.empty:
            st.success("✅ Analysis Complete!")
            st.subheader("Categorized Transactions")
            st.dataframe(tx, use_container_width=True, height=300)

            st.download_button(
                "⬇️ Download Categorized CSV",
                data=tx.to_csv(index=False).encode("utf-8"),
                file_name="categorized_transactions.csv",
                mime="text/csv"
            )

            analysis = result.get("analysis") or {}
            by_cat = analysis.get("by_category") if analysis else pd.DataFrame()
            cashflow = analysis.get("cashflow") if analysis else pd.DataFrame()
            budget = analysis.get("budget_status") if analysis else pd.DataFrame()
            recurring = analysis.get("recurring") if analysis else pd.DataFrame()

            col1, col2 = st.columns(2)
            with col1:
                st.subheader("Spend by Category")
                if not by_cat.empty:
                    fig = px.bar(by_cat, x="Category", y="Amount", title="Amount by Category")
                    st.plotly_chart(fig, use_container_width=True)
                    st.dataframe(by_cat, use_container_width=True)
            with col2:
                st.subheader("Monthly Cashflow")
                if not cashflow.empty:
                    fig2 = px.line(cashflow, x="YearMonth", y="Amount", title="Cashflow Over Time")
                    st.plotly_chart(fig2, use_container_width=True)
                    st.dataframe(cashflow, use_container_width=True)

            st.subheader("Budget Status")
            if not budget.empty:
                st.dataframe(budget, use_container_width=True)

            st.subheader("Recurring Transactions")
            if not recurring.empty:
                st.dataframe(recurring.head(50), use_container_width=True)

            st.subheader("Coaching Insights")
            st.markdown(result.get("insights", "_(No insights)_"))

            st.subheader("Export Report")
            md = result.get("report_md", "")
            st.download_button(
                "⬇️ Download Markdown Report",
                data=md.encode("utf-8"),
                file_name="finassist_report.md",
                mime="text/markdown"
            )
        else:
            st.warning("No results. Please check your input file.")
else:
    st.info("Upload data and click **Run Analysis** to start.")

st.markdown("---")
st.caption("Built for your hackathon: LangGraph agentic flow + Streamlit UI. Keep your keys safe.")
