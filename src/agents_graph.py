from __future__ import annotations
from typing import TypedDict, Dict, Any, List, Optional
import os, json
import pandas as pd
from datetime import datetime

from langgraph.graph import StateGraph, END
from langchain_openai import ChatOpenAI
from langchain_core.messages import SystemMessage, HumanMessage
from langchain_core.output_parsers import JsonOutputParser

from .rules import rule_based_category, CATEGORIES
from .finance import (
    normalize_transactions,
    aggregate_by_category,
    monthly_cashflow,
    budget_status,
    detect_recurring,
    sip_projection
)

api_key = os.getenv("OPENAI_API_KEY")


class FlowState(TypedDict, total=False):
    raw_df: pd.DataFrame
    tx_df: pd.DataFrame
    budgets: Dict[str, float]
    goals: List[Dict[str, Any]]
    insights: str
    report_md: str
    analysis: Dict[str, Any]
    errors: List[str]


def get_llm() -> Optional[ChatOpenAI]:
    api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key:
        return None
    return ChatOpenAI(model="gpt-4o-mini", temperature=0, api_key=api_key)


def safe_json(obj):
    if isinstance(obj, pd.DataFrame):
        return obj.to_dict(orient="records")
    elif isinstance(obj, pd.Timestamp) or isinstance(obj, datetime):
        return str(obj)
    elif isinstance(obj, dict):
        return {k: safe_json(v) for k, v in obj.items()}
    elif isinstance(obj, list):
        return [safe_json(v) for v in obj]
    else:
        return obj


# -------------------- NODES --------------------

def node_ingest(state: FlowState) -> FlowState:
    s = dict(state)
    df = s.get("raw_df", pd.DataFrame()).copy()

    if df.empty:
        s.setdefault("errors", []).append("Ingest error: Empty input data.")
        s["tx_df"] = pd.DataFrame()
        return s

    # Check required columns
    # Auto-fill Description if missing (for testing only)
    if "Description" not in df.columns:
     df["Description"] = "No description"


    if "Amount" not in df.columns:
        s.setdefault("errors", []).append("Ingest error: 'Amount' column missing.")
        s["tx_df"] = pd.DataFrame()
        return s

    # Convert Amount to numeric
    df["Amount"] = pd.to_numeric(df["Amount"], errors="coerce")
    df = df.dropna(subset=["Amount", "Description"])

    # Auto-fill Date if missing
    if "Date" not in df.columns:
        df["Date"] = pd.Timestamp.today()

    # Auto-fill Type if missing (silent, no warning)
    if "Type" not in df.columns:
        df["Type"] = df["Amount"].apply(lambda x: "Credit" if x > 0 else "Debit")


    # Auto-fill Type if missing
    if "Type" not in df.columns:
        df["Type"] = df["Amount"].apply(lambda x: "Credit" if x > 0 else "Debit")
        s.setdefault("errors", []).append(
            "Ingest warning: 'Type' column missing, auto-filled based on Amount sign."
        )

    # Ensure Category exists
    if "Category" not in df.columns:
        df["Category"] = "UNCATEGORIZED"

    try:
        s["tx_df"] = normalize_transactions(df)
        if s["tx_df"].empty:
            s.setdefault("errors", []).append(
                "Ingest warning: normalize_transactions returned empty. Check input Amount/Description."
            )
    except Exception as e:
        s.setdefault("errors", []).append(f"Ingest error: {e}")
        s["tx_df"] = df  # fallback to raw df

    return s


def node_categorize(state: FlowState) -> FlowState:
    s = dict(state)
    df = s.get("tx_df", pd.DataFrame()).copy()
    if df.empty:
        s.setdefault("errors", []).append("No transactions to categorize.")
        return s

    # Rule-based categorization
    rb = df["Description"].map(rule_based_category)
    df.loc[rb.notna(), "Category"] = rb[rb.notna()]

    # LLM fallback
    remaining = df["Category"] == "UNCATEGORIZED"
    if remaining.any():
        llm = get_llm()
        if llm:
            subset = df.loc[remaining, ["Description"]].copy()
            examples = subset["Description"].tolist()
            system = SystemMessage(content=(
                "You are a finance classifier. For each description, choose EXACTLY one category "
                "from this list and return JSON with an array of {description, category}."
                f"Categories: {', '.join(CATEGORIES)}. "
                "If unsure, use 'Other'. Do not invent categories."
            ))
            user = HumanMessage(content=json.dumps({"descriptions": examples}))
            out = llm.invoke([system, user])
            parser = JsonOutputParser()
            try:
                data = parser.parse(out.content)
                mapping = {}
                for item in data.get("items", data if isinstance(data, list) else []):
                    desc = item.get("description") or item.get("text") or ""
                    cat = item.get("category") or "Other"
                    mapping[desc.strip().lower()] = cat if cat in CATEGORIES else "Other"
                df.loc[remaining, "Category"] = df.loc[remaining, "Description"].map(
                    lambda x: mapping.get(str(x).strip().lower(), "Other")
                )
            except Exception:
                pass

    s["tx_df"] = df
    return s


def node_analyze(state: FlowState) -> FlowState:
    s = dict(state)
    df = s.get("tx_df", pd.DataFrame()).copy()
    if df.empty:
        s.setdefault("errors", []).append("No transactions to analyze.")
        return s

    budgets = s.get("budgets", {})
    s["analysis"] = {
        "by_category": aggregate_by_category(df),
        "cashflow": monthly_cashflow(df),
        "budget_status": budget_status(df, budgets),
        "recurring": detect_recurring(df),
    }
    return s


def node_coach(state: FlowState) -> FlowState:
    s = dict(state)
    llm = get_llm()

    analysis = s.get("analysis") or {}
    by_category = analysis.get("by_category") if analysis.get("by_category") is not None else pd.DataFrame()
    cf = analysis.get("cashflow") if analysis.get("cashflow") is not None else pd.DataFrame()
    budgets = s.get("budgets", {})
    goals = s.get("goals", [])

    if llm is None:
        s["insights"] = (
            "LLM coaching is disabled (no API key). Tip: Track top 3 spending categories, "
            "cut 10% from each this month, and move the savings to your primary goal."
        )
        return s

    for df_ in [by_category, cf]:
        for col in df_.select_dtypes(include=["datetime64[ns]"]).columns:
            df_[col] = df_[col].astype(str)

    prompt = {
        "instruction": "Give concise, actionable finance coaching. Use bullet points. "
                       "Highlight overspent budgets, biggest categories, and suggest 2-3 cuts "
                       "and 1 saving automation. Mention goals and ETA if provided.",
        "top_categories": by_category.sort_values("Amount").tail(5).to_dict(orient="records") if not by_category.empty else [],
        "cashflow_last_6": cf.tail(6).to_dict(orient="records") if not cf.empty else [],
        "budgets": budgets,
        "goals": goals,
    }

    msgs = [
        SystemMessage(content="You are a strict but supportive personal finance coach."),
        HumanMessage(content=json.dumps(prompt))
    ]
    out = llm.invoke(msgs)
    s["insights"] = out.content
    return s


def node_report(state: FlowState) -> FlowState:
    s = dict(state)
    df = s.get("tx_df", pd.DataFrame())

    analysis = s.get("analysis") or {}
    by_cat = analysis.get("by_category") if analysis.get("by_category") is not None else pd.DataFrame()
    cf = analysis.get("cashflow") if analysis.get("cashflow") is not None else pd.DataFrame()
    bud = analysis.get("budget_status") if analysis.get("budget_status") is not None else pd.DataFrame()
    goals = s.get("goals", [])

    lines = []
    lines.append("# FinAssist — Personal Finance Report\n")
    lines.append("## Overview\n")
    lines.append(f"- Transactions: **{len(df)}**\n")
    if "Date" in df.columns and not df.empty:
        lines.append(f"- Date range: **{df['Date'].min()} → {df['Date'].max()}**\n")

    lines.append("\n## Spend by Category\n")
    lines.append(by_cat.to_markdown(index=False) if not by_cat.empty else "_No category data_")

    lines.append("\n## Monthly Cashflow\n")
    lines.append(cf.to_markdown(index=False) if not cf.empty else "_No cashflow data_")

    lines.append("\n## Budget Status\n")
    lines.append(bud.to_markdown(index=False) if not bud.empty else "_No budget data_")

    if goals:
        lines.append("\n## Goals\n")
        for g in goals:
            lines.append(f"- **{g.get('name','Goal')}**: target {g.get('target_amount')} | "
                         f"monthly {g.get('monthly_contribution')} | ETA {g.get('eta','N/A')}\n")

    lines.append("\n## Coaching Insights\n")
    lines.append(s.get("insights","(No insights)"))

    s["report_md"] = "\n".join(lines)
    return s


# -------------------- GRAPH & PIPELINE --------------------

def build_graph():
    graph = StateGraph(FlowState)
    graph.add_node("ingest", node_ingest)
    graph.add_node("categorize", node_categorize)
    graph.add_node("analyze", node_analyze)
    graph.add_node("coach", node_coach)
    graph.add_node("report", node_report)

    graph.set_entry_point("ingest")
    graph.add_edge("ingest", "categorize")
    graph.add_edge("categorize", "analyze")
    graph.add_edge("analyze", "coach")
    graph.add_edge("coach", "report")
    graph.add_edge("report", END)

    return graph.compile()


def run_pipeline(raw_df: pd.DataFrame, budgets: Dict[str, float], goals: List[Dict[str, Any]]) -> FlowState:
    app = build_graph()
    init: FlowState = {"raw_df": raw_df, "budgets": budgets, "goals": goals}
    result: FlowState = app.invoke(init)
    return result


def project_goal(name: str, current_savings: float, monthly_contribution: float,
                 target_amount: float, annual_growth_rate: float=6.0):
    proj = sip_projection(current_savings, monthly_contribution, target_amount, annual_growth_rate)
    return {
        "name": name,
        "current_savings": current_savings,
        "monthly_contribution": monthly_contribution,
        "target_amount": target_amount,
        "annual_growth_rate": annual_growth_rate,
        "eta": proj["eta_date"],
        "months_needed": proj["months_needed"],
        "final_balance": proj["final_balance"],
        "history": proj["history"],
    }
