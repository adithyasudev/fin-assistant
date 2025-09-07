# FinAssist — Agentic Personal Finance (LangGraph + Streamlit)

A real-world, **agentic AI** personal finance web app built with **Streamlit** and **LangGraph**.
It ingests your transactions, auto-categorizes them (rules + LLM fallback), analyzes cashflow/budgets,
projects goal timelines, and generates an insight report.

---

## ✨ Features

- **Agentic pipeline (LangGraph):**
  1) Ingest & normalize → 2) Categorize (rules + LLM fallback) → 3) Analyze & budgets → 4) Coach insights → 5) Markdown report
- **Upload CSV/Excel** of transactions (sample provided)
- **Auto-categorization** with configurable regex rules and optional **OpenAI** fallback
- **Budgets per category**, progress and over/under
- **Goals & SIP projection** (time to target with optional growth rate)
- **Beautiful charts** (Plotly)
- **Export** categorized CSV + Markdown report
- **Local JSON persistence** for simple state (no external DB)

> LLM usage is **optional**: the app works offline with rule-based categorization. Provide `OPENAI_API_KEY` to unlock LLM fallback + coaching.

---

## 🧰 Tech Stack

- **Frontend**: Streamlit
- **Agent Orchestration**: LangGraph
- **LLM**: LangChain + OpenAI (via `langchain-openai`)
- **Data**: pandas, numpy
- **Config**: python-dotenv
- **Charts**: plotly

---

## 🚀 Quick Start (Local)

### 0) Prereqs
- Python 3.10+
- Git, VS Code (recommended)
- (Optional) OpenAI API key

### 1) Clone & Setup
```bash
# If you downloaded a ZIP, unzip and cd into the folder.
cd finassist-agentic

# Create virtual env (Windows PowerShell)
python -m venv .venv
. .venv/Scripts/Activate.ps1

# macOS/Linux
python3 -m venv .venv
source .venv/bin/activate

# Install deps
pip install -r requirements.txt
```

### 2) Configure Secrets
Create a file named `.env` in the project root (copy from `.env.example`) and set your key:
```
OPENAI_API_KEY=sk-...
```

### 3) Run
```bash
streamlit run app.py
```
Open the URL Streamlit prints (usually http://localhost:8501).

---

## ☁️ Deploy to Streamlit Cloud

1. Push this project to a **public GitHub repo**.
2. Go to **share.streamlit.io** → **New app** → pick your repo/branch.
3. **Main file path**: `app.py`
4. **Secrets** → add:
   ```
   OPENAI_API_KEY = "sk-..."
   ```
5. Deploy. First build can take a few minutes.

---

## 🧪 Sample Data

A sample CSV is included at `sample_data/transactions_sample.csv`. Use it to try the app instantly.

---

## 🧱 Project Structure

```
finassist-agentic/
├── app.py
├── requirements.txt
├── .env.example
├── README.md
├── src/
│   ├── agents_graph.py
│   ├── finance.py
│   ├── rules.py
│   └── utils.py
└── sample_data/
    └── transactions_sample.csv
```

---

## 🧭 Git & GitHub (from scratch)

```bash
# Inside the project folder
git init
git add .
git commit -m "feat: initial commit — FinAssist agentic personal finance"
# Create a new repo on GitHub named finassist-agentic, then:
git branch -M main
git remote add origin https://github.com/<your-username>/finassist-agentic.git
git push -u origin main
```

---

## 📹 Demo Video (3–5 min) — Suggested Flow

1. Problem: tracking personal finance is messy.
2. Show: upload CSV → run agentic pipeline.
3. Walkthrough: categories, budgets, goals, charts, insights, report export.
4. Architecture: explain LangGraph nodes & flow.
5. Wrap-up: originality, next steps (bill reminders, bank SMS parser, UPI webhook, etc.).

---

## ⚠️ Notes

- This project is for education/hackathon use. Verify outputs before financial decisions.
- Keep your API keys private (never commit `.env`).
