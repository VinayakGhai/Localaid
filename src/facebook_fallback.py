#!/usr/bin/env python3
"""
Zero-Cost Facebook Page Scraping Fallback Module.
Fetches public mobile web posts when Apify budget is exhausted.
"""
import re
import requests
from bs4 import BeautifulSoup
from datetime import datetime

HEADERS = {
    "User-Agent": "Mozilla/5.0 (X11; Linux x86_64; rv:120.0) Gecko/20100101 Firefox/120.0"
}

def extract_fb_url(page_input):
    if not page_input:
        return None
    if page_input.startswith("http"):
        return page_input
    clean = page_input.strip("@/ ")
    return f"https://mbasic.facebook.com/{clean}"

def scrape_fallback_page(url):
    items = []
    try:
        res = requests.get(url, headers=HEADERS, timeout=10)
        if res.status_code == 200:
            soup = BeautifulSoup(res.text, "html.parser")
            articles = soup.find_all("article") or soup.find_all("div", class_=re.compile(r"story|userContentWrapper"))
            for art in articles[:5]:
                text = art.get_text().strip()
                if len(text) > 30:
                    first_line = text.split("\n")[0][:100]
                    items.append({
                        "title": first_line,
                        "raw_text": text,
                        "url": url,
                        "page_or_feed_name": "Facebook Page",
                        "published_at": datetime.now().isoformat(),
                        "source": "facebook",
                        "source_method": "facebook-fallback",
                        "source_type": "facebook-fallback"
                    })
    except Exception as e:
        print(f"[FacebookFallback] Error fetching {url}: {e}")
    return items

def scrape_all_fallback_pages(page_urls):
    all_items = []
    for u in page_urls:
        all_items.extend(scrape_fallback_page(u))
    return all_items
