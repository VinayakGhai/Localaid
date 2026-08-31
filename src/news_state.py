#!/usr/bin/env python3
"""
State Management Module for Waybar News Daemon.
Handles SQLite database access, state rotation, and item ordering.
"""
import os
import json
import sqlite3

CONFIG_DIR = os.getenv("WAYBAR_NEWS_CONFIG_DIR", os.path.expanduser("~/.config/waybar-news-daemon"))
DB_PATH = os.path.join(CONFIG_DIR, "news.db")
STATE_PATH = os.path.join(CONFIG_DIR, "state.json")

def get_db_connection():
    os.makedirs(CONFIG_DIR, exist_ok=True)
    conn = sqlite3.connect(DB_PATH, timeout=30)
    conn.row_factory = sqlite3.Row
    return conn

from datetime import datetime, timedelta

def check_and_reset_daily_state(state):
    """Resets seen queue and index when a new calendar day arrives.
    Archives yesterday's seen items into previous_day_ids so they are excluded on the new day.
    """
    today_str = datetime.now().strftime("%Y-%m-%d")
    last_date = state.get("last_date")
    
    if not last_date:
        state["last_date"] = today_str
        state["previous_day_ids"] = []
        save_state(state)
        return state

    if last_date != today_str:
        prev_ids = set(state.get("previous_day_ids", []))
        prev_ids.update(state.get("seen_ids", []))
        
        state["last_date"] = today_str
        state["previous_day_ids"] = list(prev_ids)
        state["seen_ids"] = []
        state["current_index"] = 0
        save_state(state)

    return state

def get_state():
    state = {
        "current_index": 0,
        "seen_ids": [],
        "previous_day_ids": [],
        "last_date": datetime.now().strftime("%Y-%m-%d")
    }
    if os.path.exists(STATE_PATH):
        try:
            with open(STATE_PATH, "r", encoding="utf-8") as f:
                data = json.load(f)
                if "seen_ids" not in data or not isinstance(data["seen_ids"], list):
                    data["seen_ids"] = []
                if "previous_day_ids" not in data or not isinstance(data["previous_day_ids"], list):
                    data["previous_day_ids"] = []
                if "current_index" not in data:
                    data["current_index"] = 0
                state.update(data)
        except Exception:
            pass
    return check_and_reset_daily_state(state)

def save_state(state):
    os.makedirs(CONFIG_DIR, exist_ok=True)
    with open(STATE_PATH, "w", encoding="utf-8") as f:
        json.dump(state, f, indent=2)

def get_processed_items():
    conn = get_db_connection()
    cursor = conn.cursor()
    cutoff_iso = (datetime.now() - timedelta(hours=24)).isoformat()
    cursor.execute("""
        SELECT * FROM news_items 
        WHERE processed = 1 AND created_at >= ?
        ORDER BY created_at DESC, published_at DESC
        LIMIT 50
    """, (cutoff_iso,))
    rows = cursor.fetchall()
    conn.close()

    items = [dict(r) for r in rows]
    state = get_state()
    prev_day_ids_set = set(state.get("previous_day_ids", []))
    items = [it for it in items if it.get("id") not in prev_day_ids_set]
    return items

def get_current_item():
    items = get_processed_items()
    if not items:
        return None, 0, 0, False

    state = get_state()
    idx = state.get("current_index", 0)

    if idx >= len(items):
        idx = 0
        state["current_index"] = 0
        save_state(state)

    item = items[idx]
    has_unseen = any(it.get("seen", 0) == 0 for it in items)
    return item, idx, len(items), has_unseen

def mark_item_seen(item_id):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("UPDATE news_items SET seen = 1 WHERE id = ?", (item_id,))
    conn.commit()
    conn.close()

def rotate_next():
    items = get_processed_items()
    if not items:
        return None
    state = get_state()
    current_idx = state.get("current_index", 0)
    next_idx = (current_idx + 1) % len(items)
    state["current_index"] = next_idx
    save_state(state)
    mark_item_seen(items[next_idx]["id"])
    return items[next_idx]
