#!/usr/bin/env python3
"""
Apify Budget Tracker for Waybar News Daemon.
Ensures scraper runs stay within budget limits.
"""
import os
import json
from datetime import datetime

CONFIG_DIR = os.getenv("WAYBAR_NEWS_CONFIG_DIR", os.path.expanduser("~/.config/waybar-news-daemon"))
BUDGET_FILE = os.path.join(CONFIG_DIR, "apify_budget.json")

DAILY_LIMIT = 5

def load_budget():
    if os.path.exists(BUDGET_FILE):
        try:
            with open(BUDGET_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {"date": datetime.now().strftime("%Y-%m-%d"), "count": 0}

def save_budget(budget):
    os.makedirs(CONFIG_DIR, exist_ok=True)
    with open(BUDGET_FILE, "w", encoding="utf-8") as f:
        json.dump(budget, f, indent=2)

def can_run_apify():
    today = datetime.now().strftime("%Y-%m-%d")
    budget = load_budget()
    if budget.get("date") != today:
        budget = {"date": today, "count": 0}
        save_budget(budget)
    return budget.get("count", 0) < DAILY_LIMIT

def record_apify_run():
    today = datetime.now().strftime("%Y-%m-%d")
    budget = load_budget()
    if budget.get("date") != today:
        budget = {"date": today, "count": 0}
    budget["count"] = budget.get("count", 0) + 1
    save_budget(budget)
