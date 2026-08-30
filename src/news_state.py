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

def get_state():
    if os.path.exists(STATE_PATH):
        try:
            with open(STATE_PATH, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {"current_index": 0, "last_rotated": None}

def save_state(state):
    os.makedirs(CONFIG_DIR, exist_ok=True)
    with open(STATE_PATH, "w", encoding="utf-8") as f:
        json.dump(state, f, indent=2)

def get_processed_items():
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT * FROM news_items 
        WHERE processed = 1 
        ORDER BY created_at DESC, published_at DESC
        LIMIT 50
    """)
    rows = cursor.fetchall()
    conn.close()
    return [dict(r) for r in rows]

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
