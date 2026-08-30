#!/usr/bin/env python3
"""
Multi-Stage Location Resolution Chain for Waybar News Daemon.
Includes cross-story incident inference, official HQ fallbacks, and external search lookups.
"""
import os
import re
import json
import requests
from gazetteer_lookup import resolve_location_via_gazetteer

CONFIG_DIR = os.getenv("WAYBAR_NEWS_CONFIG_DIR", os.path.expanduser("~/.config/waybar-news-daemon"))
SOURCES_PATH = os.path.join(CONFIG_DIR, "sources.json")

def load_sources_config():
    if os.path.exists(SOURCES_PATH):
        try:
            with open(SOURCES_PATH, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {}

def is_vague_location(loc_short, loc_full=""):
    if not loc_short:
        return True
    s_lower = loc_short.lower().strip()
    if s_lower in ["unclear", "unreported", "sub-location not confirmed", "generic"]:
        return True
    return False

def check_official_hq_fallback(item, sources_cfg):
    story_type = item.get("story_type") or ""
    page_name = item.get("page_or_feed_name") or item.get("source") or ""
    
    hq_map = sources_cfg.get("official_hq_locations", {})
    for org_key, hq_address in hq_map.items():
        if org_key.lower() in page_name.lower() or org_key.lower() in (item.get("title") or "").lower():
            clean_short = f"{org_key} HQ"
            clean_full = hq_address
            return clean_short, clean_full, "high", "official-hq"
            
    if item.get("source_type") == "official":
        return "Official Agency HQ", "Official Agency Secretariat Headquarters", "medium", "official-hq"

    return None, None, None, None

def resolve_location_crossref(item, conn):
    raw_text = f"{item.get('title', '')} {item.get('raw_text', '')}"
    t_lower = raw_text.lower()
    
    crossref_indicators = [
        "same road", "same spot", "same area", "days prior", "months after", 
        "earlier incident", "prior accident", "previous crash", "same stretch"
    ]
    if not any(ind in t_lower for ind in crossref_indicators):
        return None, None, None, None

    try:
        from vector_dedupe import find_vector_prior_incident
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM news_items WHERE processed = 1 AND location_short IS NOT NULL AND location_short != '' AND location_short NOT IN ('Sub-location not confirmed', 'Exact location unclear')")
        cached_items = [dict(r) for r in cursor.fetchall()]
        v_match = find_vector_prior_incident(item, cached_items, threshold=0.28)
        if v_match and not is_vague_location(v_match.get("location_short")):
            loc_s = v_match["location_short"]
            loc_f = v_match.get("location_full", "")
            return loc_s, loc_f, "medium", "cross-referenced"
    except Exception as ve_err:
        print(f"[LocationResolver] Vector crossref warning: {ve_err}")

    return None, None, None, None

def resolve_location_full_chain(item, conn, call_llm_json_func):
    sources_cfg = load_sources_config()

    # Step 1: Official HQ Fallback Check
    hq_s, hq_f, hq_conf, hq_src = check_official_hq_fallback(item, sources_cfg)
    if hq_s:
        return hq_s, hq_f, hq_conf, hq_src

    # Step 2: Local Gazetteer & Highway Stretch Lookup
    g_s, g_f, g_conf, g_src = resolve_location_via_gazetteer(item, call_llm_json_func)
    if g_s and not is_vague_location(g_s):
        return g_s, g_f, g_conf, g_src

    # Step 3: Cross-Story Incident Inference
    xr_s, xr_f, xr_conf, xr_src = resolve_location_crossref(item, conn)
    if xr_s and not is_vague_location(xr_s):
        return xr_s, xr_f, xr_conf, xr_src

    return "Sub-location not confirmed", "Exact village/tehsil not reported", "low", "llm-inferred"
