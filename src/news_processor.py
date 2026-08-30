#!/usr/bin/env python3
"""
AI Processing Engine for Waybar News Daemon.
Handles deduplication, Devanagari translation, severity calculation, and headline synthesis.
"""
import os
import re
import json
import sqlite3
import requests
from news_state import get_db_connection
from location_resolver import resolve_location_full_chain

CONFIG_DIR = os.getenv("WAYBAR_NEWS_CONFIG_DIR", os.path.expanduser("~/.config/waybar-news-daemon"))
SOURCES_PATH = os.path.join(CONFIG_DIR, "sources.json")
OPENROUTER_API_KEY = os.environ.get("OPENROUTER_API_KEY")
OUTPUT_LANGUAGE = "en"

def has_devanagari(text):
    if not text:
        return False
    devanagari_count = sum(1 for char in text if '\u0900' <= char <= '\u097f')
    return devanagari_count > 3

def call_llm_json(prompt, model="anthropic/claude-3.5-haiku"):
    if not OPENROUTER_API_KEY:
        print("[NewsProcessor] OPENROUTER_API_KEY not set. Skipping LLM API call.")
        return None

    url = "https://openrouter.ai/api/v1/chat/completions"
    headers = {
        "Authorization": f"Bearer {OPENROUTER_API_KEY}",
        "Content-Type": "application/json"
    }
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": "You are a precise JSON generator. Output strictly valid JSON without markdown codeblocks or extra text."},
            {"role": "user", "content": prompt}
        ],
        "temperature": 0.2,
        "response_format": {"type": "json_object"}
    }

    try:
        res = requests.post(url, headers=headers, json=payload, timeout=20)
        if res.status_code == 200:
            content = res.json()["choices"][0]["message"]["content"]
            content_clean = re.sub(r"^```json\s*", "", content.strip(), flags=re.I)
            content_clean = re.sub(r"\s*```$", "", content_clean).strip()
            return json.loads(content_clean)
        else:
            print(f"[NewsProcessor] OpenRouter API error {res.status_code}: {res.text}")
    except Exception as e:
        print(f"[NewsProcessor] Exception during LLM API call: {e}")

    return None

def dedupe_and_categorize(items):
    if not items:
        return []

    try:
        from vector_dedupe import vector_deduplicate
        vector_clusters = vector_deduplicate(items, threshold=0.35)
        if vector_clusters and len(vector_clusters) < len(items):
            print(f"[NewsProcessor] Vector engine pre-clustered {len(items)} items into {len(vector_clusters)} clusters.")
            items = [vc["item"] for vc in vector_clusters]
    except Exception as v_err:
        print(f"[NewsProcessor] Vector pre-clustering warning: {v_err}")

    return [{"item": item, "category": "other"} for item in items]

def sanitize_location_full(loc_short, loc_full):
    if not loc_full:
        clean_loc = re.sub(r'^(In|Near|On|At)\s+', '', loc_short or '', flags=re.I).strip()
        if clean_loc and clean_loc.lower() not in ['sub-location not confirmed', 'exact location unclear']:
            return f"{clean_loc} area, Target District"
        return "Exact village/sub-division not reported"

    t_lower = loc_full.lower()
    event_keywords = [
        "killed", "died", "dead", "death", "injury", "injured", "injuries", "casualty", "casualties",
        "accident", "overturned", "overturns", "clash", "clashed", "murdered", "stolen", "arrested"
    ]
    if any(re.search(r'\b' + re.escape(kw) + r'\b', t_lower) for kw in event_keywords) or len(loc_full.split()) > 12:
        clean_loc = re.sub(r'^(In|Near|On|At)\s+', '', loc_short or '', flags=re.I).strip()
        if clean_loc and clean_loc.lower() not in ['sub-location not confirmed', 'exact location unclear']:
            return f"{clean_loc} area, Target District"
        return "Exact village/sub-division not reported"

    return loc_full.strip()

def compute_harm_severity(text, fatality_flag=0):
    if not text:
        return 0
    t_lower = text.lower()
    if any(re.search(r'\b' + re.escape(k) + r'\b', t_lower) for k in ["mass casualty", "multiple deaths", "catastrophe"]):
        return 10
    if fatality_flag == 1 or any(re.search(r'\b' + re.escape(k) + r'\b', t_lower) for k in ["killed", "dies", "dead", "death", "lost life", "lost lives"]):
        return 7
    if any(re.search(r'\b' + re.escape(k) + r'\b', t_lower) for k in ["critical condition", "hospitalized", "seriously injured", "severe injuries", "overturns", "overturned"]):
        return 5
    if any(re.search(r'\b' + re.escape(k) + r'\b', t_lower) for k in ["injured", "injuries", "injury", "hurt", "wounded"]):
        return 3
    return 0

def generate_headline_and_narrative(item, category):
    raw_text = item.get("raw_text") or item.get("title") or ""
    pub_date = item.get("published_at", "recently")
    source_name = item.get("page_or_feed_name", "Local News")

    prompt = f"""
You are an expert news editor writing content for a Linux status bar widget.

Article Details:
- Source: {source_name}
- Published: {pub_date}
- Category: {category}
- Raw Content: {raw_text}

STRICT INSTRUCTIONS:
1. ABSOLUTELY NO EMOJIS: Do not include any emojis anywhere in any output field.
2. FATALITY & CASUALTY SEVERITY ("harm_severity"): Integer scale from 0 to 10.
3. Set "fatality": true if harm_severity >= 7.
4. LOCATION EXTRACTION: Extract specific place name ("In [Place]", "Near [Place]").
5. HEADLINE PUNCTUATION: "short_text" must be complete (35-55 chars).
6. TRANSLATION: If source is not English, translate directly into natural English.

Return a JSON object:
{{
  "short_text": "...",
  "narrative_text": "...",
  "location_short": "In [Place]",
  "location_full": "...",
  "fatality": false,
  "harm_severity": 3
}}
"""
    result = call_llm_json(prompt)
    if result and "short_text" in result and "narrative_text" in result:
        st = result["short_text"].strip().rstrip(" ,.-;")
        nt = result["narrative_text"].strip()
        loc_short = (result.get("location_short") or "").strip()
        loc_full = (result.get("location_full") or "").strip()
        is_fatality = 1 if result.get("fatality") is True else 0
        raw_sev = result.get("harm_severity")
        calc_sev = compute_harm_severity(st + " " + nt + " " + raw_text, is_fatality)
        try:
            harm_sev = max(int(raw_sev), calc_sev) if raw_sev is not None else calc_sev
        except Exception:
            harm_sev = calc_sev

        loc_full = sanitize_location_full(loc_short, loc_full)

        if not has_devanagari(st) and not has_devanagari(nt):
            return st, nt, loc_short, loc_full, is_fatality, harm_sev

    print(f"[NewsProcessor] LLM pass pending for item {item.get('id')}.")
    return None, None, None, None, None, 0

def process_unprocessed_news():
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM news_items WHERE processed = 0")
    unprocessed = [dict(r) for r in cursor.fetchall()]

    if not unprocessed:
        print("[NewsProcessor] No unprocessed news items found.")
        conn.close()
        return

    categorized = dedupe_and_categorize(unprocessed)
    for cat_item in categorized:
        item = cat_item["item"]
        category = cat_item["category"]

        st, nt, loc_short, loc_full, is_fatality, harm_sev = generate_headline_and_narrative(item, category)
        if st and nt:
            resolved_loc_short, resolved_loc_full, conf, src = resolve_location_full_chain(item, conn, call_llm_json)
            final_loc_short = resolved_loc_short if resolved_loc_short and resolved_loc_short != "Sub-location not confirmed" else loc_short
            final_loc_full = resolved_loc_full if resolved_loc_full and resolved_loc_full != "Exact village/tehsil not reported" else loc_full

            cursor.execute("""
                UPDATE news_items
                SET short_text = ?, narrative_text = ?, category = ?,
                    location_short = ?, location_full = ?, location_confidence = ?, location_source = ?,
                    fatality = ?, harm_severity = ?, processed = 1
                WHERE id = ?
            """, (st, nt, category, final_loc_short, final_loc_full, conf, src, is_fatality, harm_sev, item["id"]))

    conn.commit()
    conn.close()

if __name__ == "__main__":
    process_unprocessed_news()
