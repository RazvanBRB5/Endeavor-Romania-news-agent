"""
Endeavor Romania — Founder Pipeline Scraper
============================================
Colectează știri despre startup-uri românești din surse RSS publice,
extrage companiile noi și le adaugă în data/founders.json pentru review uman.

Surse acoperite:
  1. The Recursive (RSS)
  2. EU-Startups (RSS) — filtrat pe Romania
  3. StartupCafe.ro (RSS)
  4. Google News RSS — căutări multiple
  5. Sifted (RSS) — filtrat pe Romania

Cum se rulează local:
  pip install -r requirements.txt
  python collect.py

Cum se rulează automat (GitHub Actions):
  → Vezi .github/workflows/weekly_scrape.yml
"""

import json
import re
import hashlib
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

try:
    import feedparser
    import requests
    from bs4 import BeautifulSoup
except ImportError:
    print("ERROR: Dependențele lipsesc. Rulează: pip install -r requirements.txt")
    sys.exit(1)

# ──────────────────────────────────────────────────────────────────────────────
# CONFIG
# ──────────────────────────────────────────────────────────────────────────────

REPO_ROOT = Path(__file__).resolve().parent.parent
DATA_FILE  = REPO_ROOT / "data" / "founders.json"

RSS_FEEDS = [
    {
        "name": "The Recursive",
        "url":  "https://therecursive.com/feed/",
        "filter_ro": False,  # already Romanian-focused
    },
    {
        "name": "EU-Startups",
        "url":  "https://www.eu-startups.com/feed/",
        "filter_ro": True,   # filter for Romania mentions
    },
    {
        "name": "StartupCafe",
        "url":  "https://www.startupcafe.ro/feed/",
        "filter_ro": False,
    },
    {
        "name": "Google News — Romania startup",
        "url":  "https://news.google.com/rss/search?q=Romania+startup+funding&hl=en-US&gl=US&ceid=US:en",
        "filter_ro": False,
    },
    {
        "name": "Google News — Romanian founder",
        "url":  "https://news.google.com/rss/search?q=%22Romanian+founder%22+OR+%22Romanian+startup%22+funding&hl=en-US&gl=US&ceid=US:en",
        "filter_ro": False,
    },
    {
        "name": "Google News — startup Romania RO",
        "url":  "https://news.google.com/rss/search?q=startup+Romania+finantare&hl=ro&gl=RO&ceid=RO:ro",
        "filter_ro": False,
    },
]

# Romanian city names (used to detect location)
RO_CITIES = {
    "bucurești": {"lat": 44.4268, "lng": 26.1025, "canonical": "București"},
    "bucharest":  {"lat": 44.4268, "lng": 26.1025, "canonical": "București"},
    "cluj":       {"lat": 46.7712, "lng": 23.6236, "canonical": "Cluj-Napoca"},
    "cluj-napoca":{"lat": 46.7712, "lng": 23.6236, "canonical": "Cluj-Napoca"},
    "iași":       {"lat": 47.1585, "lng": 27.6014, "canonical": "Iași"},
    "iasi":       {"lat": 47.1585, "lng": 27.6014, "canonical": "Iași"},
    "timișoara":  {"lat": 45.7489, "lng": 21.2087, "canonical": "Timișoara"},
    "timisoara":  {"lat": 45.7489, "lng": 21.2087, "canonical": "Timișoara"},
    "brașov":     {"lat": 45.6579, "lng": 25.6012, "canonical": "Brașov"},
    "brasov":     {"lat": 45.6579, "lng": 25.6012, "canonical": "Brașov"},
    "sibiu":      {"lat": 45.7983, "lng": 24.1256, "canonical": "Sibiu"},
    "oradea":     {"lat": 47.0722, "lng": 21.9218, "canonical": "Oradea"},
    "constanța":  {"lat": 44.1598, "lng": 28.6348, "canonical": "Constanța"},
    "constanta":  {"lat": 44.1598, "lng": 28.6348, "canonical": "Constanța"},
    "craiova":    {"lat": 44.3302, "lng": 23.7949, "canonical": "Craiova"},
    "galați":     {"lat": 45.4353, "lng": 28.0080, "canonical": "Galați"},
    "galati":     {"lat": 45.4353, "lng": 28.0080, "canonical": "Galați"},
    "pitești":    {"lat": 44.8565, "lng": 24.8692, "canonical": "Pitești"},
    "pitesti":    {"lat": 44.8565, "lng": 24.8692, "canonical": "Pitești"},
}

# Regex patterns for funding amounts
AMOUNT_PATTERNS = [
    r'\$\s*([\d,.]+)\s*(billion|B)',    # $1.5 billion / $1.5B
    r'\$\s*([\d,.]+)\s*(million|M)',    # $5 million / $5M
    r'\€\s*([\d,.]+)\s*(billion|B)',    # €1.5B
    r'\€\s*([\d,.]+)\s*(million|M)',    # €10M
    r'([\d,.]+)\s*(million|M)\s*(EUR|USD|\$|\€)',  # 10 million EUR
    r'([\d,.]+)\s*(billion|B)\s*(EUR|USD|\$|\€)',
    r'(\d+(?:\.\d+)?)\s*milioane',     # Romanian: 10 milioane
    r'(\d+(?:\.\d+)?)\s*miliard',      # Romanian: 1 miliard
]

# Stage detection keywords
STAGE_KEYWORDS = {
    "IPO": ["ipo", "listed on", "nasdaq", "nyse", "went public"],
    "Series C": ["series c", "round c", "runda c"],
    "Series B": ["series b", "round b", "runda b"],
    "Series A": ["series a", "round a", "runda a"],
    "Seed": ["seed round", "seed funding", "runda seed", "seed investment"],
    "Pre-Seed": ["pre-seed", "preseed", "pre seed"],
    "Growth": ["growth round", "expansion round", "growth capital"],
}

# Romania relevance keywords
RO_KEYWORDS = [
    "romania", "românia", "romanian", "român", "bucurești", "bucharest",
    "cluj", "iași", "iasi", "timișoara", "timisoara",
    "early game ventures", "gapminder", "sparking capital", "roca x",
    "how to web", "innovation labs", "seedblink",
]

# ──────────────────────────────────────────────────────────────────────────────
# HELPERS
# ──────────────────────────────────────────────────────────────────────────────

def is_romania_relevant(text: str) -> bool:
    """Check if an article is relevant to Romanian ecosystem."""
    text_lower = text.lower()
    return any(kw in text_lower for kw in RO_KEYWORDS)


def extract_funding_amount(text: str) -> int | None:
    """Try to extract a funding amount in USD from article text."""
    text_clean = text.replace(",", "")
    for pattern in AMOUNT_PATTERNS:
        match = re.search(pattern, text_clean, re.IGNORECASE)
        if match:
            groups = match.groups()
            try:
                amount_str = groups[0].replace(",", "")
                amount = float(amount_str)
                unit = groups[1].lower() if len(groups) > 1 else ""
                if "billion" in unit or unit == "b" or "miliard" in unit:
                    return int(amount * 1_000_000_000)
                elif "million" in unit or unit == "m" or "milioane" in unit:
                    return int(amount * 1_000_000)
                else:
                    return int(amount)
            except (ValueError, IndexError):
                continue
    return None


def detect_stage(text: str) -> str:
    """Detect funding stage from text."""
    text_lower = text.lower()
    for stage, keywords in STAGE_KEYWORDS.items():
        if any(kw in text_lower for kw in keywords):
            return stage
    return "Unknown"


def detect_city(text: str) -> dict | None:
    """Detect Romanian city from text."""
    text_lower = text.lower()
    for city_key, city_data in RO_CITIES.items():
        if city_key in text_lower:
            return city_data
    return None


def extract_date(entry) -> str | None:
    """Extract publish date from RSS entry."""
    if hasattr(entry, 'published_parsed') and entry.published_parsed:
        try:
            dt = datetime(*entry.published_parsed[:6])
            return dt.strftime("%Y-%m")
        except Exception:
            pass
    return datetime.now(timezone.utc).strftime("%Y-%m")


def make_id(company_name: str, source: str) -> str:
    """Generate a stable ID for a company entry."""
    raw = f"{company_name.lower()}-{source.lower()}"
    return hashlib.md5(raw.encode()).hexdigest()[:12]


def get_text(entry) -> str:
    """Get combined text from RSS entry for analysis."""
    title   = getattr(entry, 'title', '') or ''
    summary = getattr(entry, 'summary', '') or ''
    # Strip HTML tags from summary
    soup = BeautifulSoup(summary, 'html.parser')
    clean_summary = soup.get_text(separator=' ')
    return f"{title} {clean_summary}"


def extract_company_name_heuristic(title: str) -> str | None:
    """
    Very simple heuristic: look for company names in funding headlines.
    Pattern: "CompanyName raises/secures/announces $XM"
    """
    patterns = [
        r'^([A-Z][A-Za-z0-9\.\-\_\s]{2,30}?)\s+(?:raises?|secures?|closes?|announces?|lands?|gets?|bags?)\s+',
        r'^([A-Z][A-Za-z0-9\.\-\_\s]{2,30}?)\s+(?:ridică|obține|anunță|primește)\s+',
        r'^Romanian\s+(?:startup\s+)?([A-Z][A-Za-z0-9\.\-\_\s]{2,30}?)\s+(?:raises?|secures?)',
    ]
    for pat in patterns:
        m = re.match(pat, title.strip())
        if m:
            name = m.group(1).strip()
            # Filter out common false positives
            if len(name) > 2 and name.lower() not in ('the', 'a', 'an', 'this', 'new'):
                return name
    return None


# ──────────────────────────────────────────────────────────────────────────────
# MAIN SCRAPER
# ──────────────────────────────────────────────────────────────────────────────

def load_existing_data() -> dict:
    """Load existing founders.json."""
    if DATA_FILE.exists():
        with open(DATA_FILE, 'r', encoding='utf-8') as f:
            return json.load(f)
    return {"metadata": {}, "companies": [], "pending_review": []}


def get_existing_ids(data: dict) -> set:
    """Get all existing company/article IDs to avoid duplicates."""
    ids = set()
    for c in data.get("companies", []):
        ids.add(c.get("id", ""))
    for c in data.get("pending_review", []):
        ids.add(c.get("id", ""))
    return ids


def scrape_feeds() -> list[dict]:
    """Scrape all RSS feeds and return list of candidate entries."""
    candidates = []
    headers = {
        "User-Agent": "Mozilla/5.0 (compatible; EndeavourRomaniaBot/1.0; +https://endeavor.org)"
    }

    for feed_config in RSS_FEEDS:
        print(f"  → Fetching: {feed_config['name']}")
        try:
            resp = requests.get(feed_config["url"], headers=headers, timeout=15)
            resp.raise_for_status()
            feed = feedparser.parse(resp.content)
        except Exception as e:
            print(f"    ⚠ Error: {e}")
            continue

        for entry in feed.entries[:30]:  # max 30 per feed
            text = get_text(entry)

            # Check Romania relevance
            if feed_config.get("filter_ro") and not is_romania_relevant(text):
                continue

            # Must contain funding signal
            amount = extract_funding_amount(text)
            has_funding_keyword = any(kw in text.lower() for kw in [
                "raises", "raised", "funding", "investment", "finantare",
                "ridica", "runda", "round", "secures", "closes", "backs",
                "invests", "investitie", "capital", "seed", "series"
            ])

            if not (amount or has_funding_keyword):
                continue

            company_name = extract_company_name_heuristic(entry.get('title', ''))
            city_data    = detect_city(text)
            stage        = detect_stage(text)
            pub_date     = extract_date(entry)

            link = getattr(entry, 'link', None) or ''
            entry_id = make_id(entry.get('title', link), feed_config['name'])

            candidates.append({
                "id": f"scraped-{entry_id}",
                "company": company_name or "[VERIFICĂ TITLUL]",
                "founder": "",
                "city":    city_data["canonical"] if city_data else "România (verifică)",
                "country": "Romania",
                "lat":     city_data["lat"] if city_data else 45.8,
                "lng":     city_data["lng"] if city_data else 24.9,
                "sector":  "",
                "stage":   stage if stage != "Unknown" else "",
                "funding_total_usd": amount or 0,
                "last_round_amount_usd": amount or 0,
                "last_round_date": pub_date,
                "last_round_type": stage if stage != "Unknown" else "",
                "investors": [],
                "traction": "low",
                "international": False,
                "website": "",
                "source_url":  link,
                "source_name": feed_config["name"],
                "description": entry.get('title', ''),
                "added_date":  datetime.now(timezone.utc).strftime("%Y-%m-%d"),
                "status":      "needs_review",
                "tags":        [],
                "needs_verification": True,
                "_raw_title":  entry.get('title', ''),
            })

    return candidates


def save_data(data: dict):
    """Save updated founders.json."""
    DATA_FILE.parent.mkdir(parents=True, exist_ok=True)
    data["metadata"]["last_updated"] = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    data["metadata"]["total_companies"] = len(data.get("companies", []))
    data["metadata"]["pending_review_count"] = len(data.get("pending_review", []))

    with open(DATA_FILE, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    print(f"\n✅ Salvat: {DATA_FILE}")


def print_summary(new_entries: list, skipped: int):
    print(f"\n{'='*60}")
    print(f"SUMAR SCRAPING — {datetime.now().strftime('%Y-%m-%d %H:%M')}")
    print(f"{'='*60}")
    print(f"  Articole noi adăugate în pending_review : {len(new_entries)}")
    print(f"  Articole duplicate (skip)               : {skipped}")
    if new_entries:
        print(f"\n  📋 Intrări noi de verificat:")
        for e in new_entries:
            print(f"    • {e['company'][:40]:<40} [{e['source_name']}]")
            if e.get('funding_total_usd'):
                amt = e['funding_total_usd']
                print(f"      💰 ${amt/1e6:.1f}M | {e['stage']} | {e['city']}")
    print(f"\n  ⚠️  Deschide data/founders.json și mută intrările")
    print(f"      verificate din 'pending_review' în 'companies'.")
    print(f"{'='*60}\n")


# ──────────────────────────────────────────────────────────────────────────────
# ENTRY POINT
# ──────────────────────────────────────────────────────────────────────────────

def main():
    print("\n🔍 Endeavor Romania — Founder Pipeline Scraper")
    print(f"   {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")

    print("📂 Încarc datele existente...")
    data = load_existing_data()
    existing_ids = get_existing_ids(data)
    print(f"   {len(data.get('companies',[]))} companii existente, "
          f"{len(data.get('pending_review',[]))} în pending_review\n")

    print("📡 Fetch RSS feeds...")
    candidates = scrape_feeds()
    print(f"\n   {len(candidates)} articole relevante găsite")

    # Deduplicate
    new_entries = []
    skipped = 0
    for c in candidates:
        if c["id"] not in existing_ids:
            new_entries.append(c)
            existing_ids.add(c["id"])
        else:
            skipped += 1

    # Add to pending_review
    if "pending_review" not in data:
        data["pending_review"] = []
    data["pending_review"].extend(new_entries)

    save_data(data)
    print_summary(new_entries, skipped)


if __name__ == "__main__":
    main()
