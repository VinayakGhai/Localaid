#!/usr/bin/env python3
"""
Constrained Local Gazetteer Lookup Engine for Waybar News Daemon.
Performs place-candidate matching against a local SQLite gazetteer database.
"""
import os
import json
import sqlite3
import re

CONFIG_DIR = os.getenv("WAYBAR_NEWS_CONFIG_DIR", os.path.expanduser("~/.config/waybar-news-daemon"))
GAZETTEER_DB_PATH = os.path.join(CONFIG_DIR, "gazetteer.db")

HIGHWAY_STRETCHES = [
    {"keywords": ["highway", "interstate", "expressway", "road accident", "overturned on highway"], "location_short": "On Main Highway", "location_full": "Highway stretch in local district"}
]

def init_gazetteer_db():
    os.makedirs(CONFIG_DIR, exist_ok=True)
    conn = sqlite3.connect(GAZETTEER_DB_PATH)
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS gazetteer (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            name_variants TEXT NOT NULL,
            place_type TEXT NOT NULL,
            source TEXT NOT NULL,
            sub_division TEXT,
            lat REAL,
            lon REAL
        )
    """)
    conn.commit()
    conn.close()

def is_personal_name_context(text, word):
    if not text or not word:
        return False
    pattern = re.compile(r'\b(shri|smt|mr|mrs|dr|dev|devi|dassi|ram|singh|kumar|lal|chand|councillor)\s+' + re.escape(word) + r'\b', re.IGNORECASE)
    if pattern.search(text):
        return True
    pattern_after = re.compile(r'\b' + re.escape(word) + r'\s+(devi|dassi|ram|singh|kumar|lal|chand)\b', re.IGNORECASE)
    if pattern_after.search(text):
        return True
    return False

def find_gazetteer_candidates(raw_text):
    if not raw_text or not os.path.exists(GAZETTEER_DB_PATH):
        return []
        
    conn = sqlite3.connect(GAZETTEER_DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    cursor.execute("SELECT id, name, name_variants, place_type, sub_division FROM gazetteer")
    rows = cursor.fetchall()
    conn.close()
    
    raw_lower = raw_text.lower()
    candidates = []
    seen_names = set()
    
    for r in rows:
        place_name = r["name"]
        try:
            if r["name_variants"] and r["name_variants"].startswith("["):
                variants = json.loads(r["name_variants"])
            else:
                variants = [v.strip() for v in (r["name_variants"] or "").split(",") if v.strip()]
        except Exception:
            variants = [r["name_variants"]] if r["name_variants"] else [place_name]
        
        matched_variant = None
        for v in variants:
            v_clean = v.strip()
            if len(v_clean) >= 3 and v_clean.lower() in raw_lower:
                if not is_personal_name_context(raw_text, v_clean):
                    matched_variant = v_clean
                    break
                    
        if matched_variant and place_name not in seen_names:
            seen_names.add(place_name)
            candidates.append({
                "id": r["id"],
                "name": place_name,
                "matched_variant": matched_variant,
                "type": r["place_type"],
                "sub_division": r["sub_division"] or "Local District"
            })
            
    return candidates

def resolve_highway_location(text):
    if not text:
        return None, None, None, None
    t_lower = text.lower()
    for hwy in HIGHWAY_STRETCHES:
        if any(kw in t_lower for kw in hwy["keywords"]):
            return hwy["location_short"], hwy["location_full"], "medium", "highway-resolved"
    return None, None, None, None

def resolve_location_via_gazetteer(item, call_llm_json_func):
    """Main entry point: resolves location against local gazetteer DB or highway stretches."""
    raw_text = f"{item.get('title', '')} {item.get('short_text', '')} {item.get('raw_text', '')}"
    candidates = find_gazetteer_candidates(raw_text)
    
    if not candidates:
        h_short, h_full, h_conf, h_src = resolve_highway_location(raw_text)
        if h_short:
            return h_short, h_full, h_conf, h_src
        return None, None, "low", "llm-inferred"
        
    cand_summary = "\n".join([f"- {c['name']} (Sub-division: {c['sub_division']}, Type: {c['type']})" for c in candidates[:8]])
    
    prompt = f"""
You are a precise geographical entity resolver for the target local area.

Article Text:
"{raw_text[:800]}"

Known Candidate Places from Gazetteer:
{cand_summary}

STRICT INSTRUCTIONS:
1. Select the specific place(s) from the candidate list above that are mentioned as event locations in the article.
2. Return JSON:
{{
  "selected_name": "PlaceName",
  "location_short": "In PlaceName",
  "location_full": "PlaceName sub-division, Target District"
}}
If none of the candidates are true event locations, return {{"selected_name": null}}.
"""
    result = call_llm_json_func(prompt)
    if result and result.get("selected_name"):
        sel_name = result["selected_name"].strip()
        loc_short = result.get("location_short", f"In {sel_name}").strip()
        loc_full = result.get("location_full", f"{sel_name}, Target District").strip()
        return loc_short, loc_full, "high", "gazetteer-matched"
        
    top = candidates[0]
    loc_short = f"In {top['name']}"
    loc_full = f"{top['name']} ({top['type']}), {top['sub_division']} sub-division, Target District"
    return loc_short, loc_full, "medium", "gazetteer-matched"
