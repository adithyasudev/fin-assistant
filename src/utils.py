import json, os
from typing import Any, Dict

def load_budgets(defaults: Dict[str, float]) -> Dict[str, float]:
    path = "budgets.json"
    if os.path.exists(path):
        try:
            return json.load(open(path, "r"))
        except Exception:
            return defaults.copy()
    return defaults.copy()

def save_budgets(budgets: Dict[str, float]) -> None:
    with open("budgets.json", "w") as f:
        json.dump(budgets, f, indent=2)
