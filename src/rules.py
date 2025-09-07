import re
from typing import Optional

# Simple, extendable regex → category rules.
# Order matters: first match wins.
RULES = [
    (r"(?i)salary|payroll|income|credit interest", "Income"),
    (r"(?i)rent|landlord|lease", "Rent"),
    (r"(?i)swiggy|zomato|restaurant|cafe|kfc|mcdonald|pizza", "Dining"),
    (r"(?i)amazon|flipkart|myntra|ajio|shopping|retail|lifestyle|shoppers", "Shopping"),
    (r"(?i)bigbasket|grofer|grocery|supermarket|more|d-mart|dmart", "Groceries"),
    (r"(?i)uber|ola|rapido|metro|bus|train|rail|cab|taxi|transport", "Transport"),
    (r"(?i)fuel|petrol|diesel|hpcl|bpcl|ioc|shell", "Fuel"),
    (r"(?i)electricity|power|water bill|gas bill|broadband|internet|wifi|mobile bill|recharge",
     "Utilities"),
    (r"(?i)netflix|prime|hotstar|spotify|youtube premium|subscription|saas", "Subscriptions"),
    (r"(?i)pharmacy|medical|hospital|clinic|diagnostic|health|insurance", "Healthcare"),
    (r"(?i)school|tuition|course|udemy|coursera|education", "Education"),
    (r"(?i)mutual fund|sip|nps|pf|stock|demat|brokerage|coin|groww|zerodha|upstox|angel",
     "Investments"),
    (r"(?i)atm|cash withdrawal|transfer|upi to|imps|neft|rtgs", "Transfers"),
    (r"(?i)fee|charge|penalty|fine", "Fees"),
]

CATEGORIES = [
    "Income","Rent","Groceries","Dining","Transport","Fuel","Shopping",
    "Utilities","Healthcare","Subscriptions","Entertainment","Education",
    "Transfers","Investments","Fees","Other"
]

def rule_based_category(text: str) -> Optional[str]:
    if not text:
        return None
    for pattern, cat in RULES:
        if re.search(pattern, text):
            return cat
    return None
