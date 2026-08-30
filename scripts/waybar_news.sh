#!/usr/bin/env bash
# Waybar News Daemon Helper Script
# Handles click events, url opening, clipboard copying, and waybar JSON rendering.

CONFIG_DIR="${WAYBAR_NEWS_CONFIG_DIR:-$HOME/.config/waybar-news-daemon}"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PARENT_DIR="$(dirname "$SCRIPT_DIR")"
export PYTHONPATH="$PARENT_DIR/src:$PYTHONPATH"

OPEN_URL=0
COPY_TEXT=0
NEXT_ITEM=0

for arg in "$@"; do
    case $arg in
        --open-url) OPEN_URL=1 ;;
        --copy) COPY_TEXT=1 ;;
        --next) NEXT_ITEM=1 ;;
    esac
done

python3 - << 'EOF' "$OPEN_URL" "$COPY_TEXT" "$NEXT_ITEM" "$CONFIG_DIR"
import sys, os, subprocess, json, html, re
from datetime import datetime

open_url_flag = sys.argv[1] == "1"
copy_text_flag = sys.argv[2] == "1"
next_item_flag = sys.argv[3] == "1"
config_dir = sys.argv[4]

os.environ["WAYBAR_NEWS_CONFIG_DIR"] = config_dir

try:
    from gi.repository import Gdk
    display = Gdk.Display.get_default()
    if display:
        screen = display.get_default_screen()
        window = screen.get_root_window()
        if window:
            _, x, y, mask = window.get_pointer()
            if mask & Gdk.ModifierType.SHIFT_MASK:
                open_url_flag = True
except Exception:
    pass

from news_state import get_current_item, rotate_next, get_processed_items

if next_item_flag and not open_url_flag:
    item = rotate_next()
else:
    item, idx, total, has_unseen = get_current_item()

if not item:
    print(json.dumps({"text": "No News Available", "tooltip": "No processed news stories in database.", "class": "news-empty"}))
    sys.exit(0)

if open_url_flag:
    url = item.get("url")
    if url:
        try:
            subprocess.Popen(["xdg-open", url], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except Exception:
            pass
    sys.exit(0)

if copy_text_flag:
    short_t = item.get("short_text") or item.get("title") or ""
    narrative_t = item.get("narrative_text") or item.get("raw_text") or ""
    clean_n = re.sub(r"<[^>]+>", "", narrative_t).strip()
    copy_payload = f"{short_t}\n\n{clean_n}"
    try:
        proc = subprocess.Popen(["wl-copy"], stdin=subprocess.PIPE)
        proc.communicate(input=copy_payload.encode("utf-8"))
    except Exception:
        pass
    sys.exit(0)

item, idx, total, has_unseen = get_current_item()
short_text = item.get("short_text") or item.get("title") or "Local News"
narrative_text = item.get("narrative_text") or item.get("raw_text") or ""
cat = item.get("category") or "other"
source_name = item.get("page_or_feed_name") or item.get("source") or "News"

loc_short = item.get("location_short") or "Sub-location not confirmed"
loc_full = item.get("location_full") or "Exact village/sub-division not reported"

clean_short_text = html.escape(short_text)
clean_narrative = html.escape(re.sub(r"<[^>]+>", "", narrative_text).strip())
clean_source = html.escape(source_name)
clean_cat = html.escape(cat.upper())

loc_block = f"Location: <b>{html.escape(loc_short)}</b>\nAddress: {html.escape(loc_full)}"
formatted_tooltip = f"<b>[{clean_cat}] {clean_source}</b>\n{loc_block}\n\n{clean_narrative}\n\n<i>(Story {idx + 1} of {total} • Click to rotate)</i>"

harm_sev = item.get("harm_severity", 0) or 0
css_class = f"news-{cat}"
if harm_sev >= 7:
    css_class += f" news-fatality severity-critical severity-{harm_sev}"
elif harm_sev >= 4:
    css_class += f" severity-high severity-{harm_sev}"
elif harm_sev >= 1:
    css_class += f" severity-med severity-{harm_sev}"

output = {
    "text": clean_short_text,
    "tooltip": formatted_tooltip,
    "class": css_class
}
print(json.dumps(output))
EOF
