#!/usr/bin/env python3
"""
Multi-Source News Fetching Daemon Module.
Fetches candidate items across RSS, YouTube RSS, Official HTML Scrapers, NewsAPI, Telegram, and Facebook.
"""
import os
import sys
import json
import sqlite3
import hashlib
import requests
import feedparser
from datetime import datetime
from bs4 import BeautifulSoup
from apify_budget import can_run_apify, record_apify_run
from facebook_fallback import scrape_all_fallback_pages, extract_fb_url

CONFIG_DIR = os.getenv("WAYBAR_NEWS_CONFIG_DIR", os.path.expanduser("~/.config/waybar-news-daemon"))
DB_PATH = os.path.join(CONFIG_DIR, "news.db")
SOURCES_PATH = os.path.join(CONFIG_DIR, "sources.json")

def load_config():
    if os.path.exists(SOURCES_PATH):
        try:
            with open(SOURCES_PATH, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {"keywords": []}

def detect_language(text):
    if not text:
        return "en"
    devanagari_count = sum(1 for char in text if '\u0900' <= char <= '\u097f')
    return "hi" if devanagari_count > 3 else "en"

def init_db():
    os.makedirs(CONFIG_DIR, exist_ok=True)
    conn = sqlite3.connect(DB_PATH, timeout=30)
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS news_items (
            id TEXT PRIMARY KEY,
            title TEXT,
            source TEXT,
            source_method TEXT,
            source_type TEXT DEFAULT 'rss',
            page_or_feed_name TEXT,
            url TEXT,
            published_at TEXT,
            raw_text TEXT,
            category TEXT,
            short_text TEXT,
            narrative_text TEXT,
            location_short TEXT,
            location_full TEXT,
            location_confidence TEXT DEFAULT 'high',
            location_source TEXT DEFAULT 'llm-inferred',
            story_type TEXT DEFAULT 'event',
            fatality INTEGER DEFAULT 0,
            harm_severity INTEGER DEFAULT 0,
            seen INTEGER DEFAULT 0,
            language TEXT DEFAULT 'en',
            processed INTEGER DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    conn.commit()
    conn.close()

def generate_id(url, title):
    base = (url or "") + (title or "")
    return hashlib.sha256(base.encode("utf-8")).hexdigest()[:16]

def matches_keywords(text, config):
    if not text:
        return False
    text_lower = text.lower()
    keywords = config.get("keywords", [])
    if not keywords:
        return True
    return any(kw.lower() in text_lower for kw in keywords)

def fetch_rss_feeds(sources_config):
    items = []
    feeds = sources_config.get("rss_feeds", []) + sources_config.get("rss_sources", [])
    print(f"[NewsFetcher] Fetching {len(feeds)} RSS feeds...")
    for feed in feeds:
        name = feed.get("name") if isinstance(feed, dict) else "RSS Feed"
        url = feed.get("url") if isinstance(feed, dict) else feed
        try:
            res = feedparser.parse(url)
            if res.entries:
                for entry in res.entries:
                    title = entry.get("title", "")
                    summary = entry.get("summary", "") or entry.get("description", "")
                    link = entry.get("link", "")
                    published = entry.get("published", "") or datetime.now().isoformat()
                    full_text = f"{title}. {summary}"
                    items.append({
                        "title": title,
                        "raw_text": full_text,
                        "url": link,
                        "page_or_feed_name": name,
                        "published_at": published,
                        "source": "rss",
                        "source_method": "rss",
                        "source_type": "rss"
                    })
        except Exception as e:
            print(f"[NewsFetcher] Error fetching RSS feed {name}: {e}")
    return items

def fetch_all():
    init_db()
    sources_config = load_config()
    all_candidates = []

    all_candidates.extend(fetch_rss_feeds(sources_config))

    conn = sqlite3.connect(DB_PATH, timeout=30)
    cursor = conn.cursor()
    saved_count = 0

    for item in all_candidates:
        combined_text = f"{item.get('title', '')} {item.get('raw_text', '')}"
        if not matches_keywords(combined_text, sources_config):
            continue

        lang = detect_language(combined_text)
        item_id = generate_id(item.get("url"), item.get("title"))
        src_type = item.get("source_type") or "rss"

        try:
            cursor.execute("""
                INSERT INTO news_items (id, title, source, source_method, source_type, page_or_feed_name, url, published_at, raw_text, language, processed)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0)
            """, (
                item_id,
                item.get("title"),
                item.get("source"),
                item.get("source_method"),
                src_type,
                item.get("page_or_feed_name"),
                item.get("url"),
                item.get("published_at"),
                item.get("raw_text"),
                lang
            ))
            saved_count += 1
        except sqlite3.IntegrityError:
            pass

    conn.commit()
    conn.close()
    print(f"[NewsFetcher] Fetch complete. Saved {saved_count} new candidate stories.")

if __name__ == "__main__":
    fetch_all()
