"""
Google News RSS scraper for South India real estate builder launches.
"""

import hashlib
import logging
import time
import xml.etree.ElementTree as ET
import re
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime

import requests

logger = logging.getLogger(__name__)

RSS_BASE = "https://news.google.com/rss/search"

SEARCH_QUERIES = [
    "builder launch Bangalore real estate",
    "new project launch Chennai apartments",
    "real estate launch Hyderabad",
    "apartment launch Kerala",
    "villa project launch Kochi",
    "housing project launch Bangalore",
    "new township launch Bangalore",
    "RERA approved project Bangalore",
    "builder launch South India real estate",
    "luxury apartments launch Chennai",
    "plotted development Hyderabad launch",
    "new residential project Hyderabad",
    "builder offer Kochi flats launch",
    "real estate Pune new launch",
    "pre-launch apartment Bangalore",
]

CITY_PATTERNS = {
    "Bangalore": [
        "bangalore", "bengaluru", "whitefield", "sarjapur", "electronic city",
        "hebbal", "yelahanka", "devanahalli", "hsr layout", "koramangala",
        "marathahalli", "jp nagar", "bannerghatta", "kanakapura",
    ],
    "Chennai": [
        "chennai", "madras", "omr", "ecr", "sholinganallur", "velachery",
        "tambaram", "porur", "anna nagar", "adyar", "t nagar", "guindy",
    ],
    "Hyderabad": [
        "hyderabad", "cyberabad", "gachibowli", "hitech city", "kondapur",
        "miyapur", "kokapet", "financial district", "kukatpally", "secunderabad",
        "jubilee hills", "banjara hills",
    ],
    "Kochi": [
        "kochi", "cochin", "ernakulam", "kakkanad", "edapally",
        "thrippunithura", "aluva", "kalamassery",
    ],
    "Kerala": [
        "kerala", "trivandrum", "thiruvananthapuram", "kozhikode", "calicut",
        "thrissur", "palakkad", "kollam", "kannur", "kottayam",
    ],
    "Pune": [
        "pune", "hinjewadi", "wakad", "baner", "kharadi", "viman nagar",
        "hadapsar", "kothrud", "aundh", "koregaon park",
    ],
}

BUILDER_KEYWORDS = [
    "launch", "new launch", "pre-launch", "booking open", "new project",
    "new tower", "rera", "luxury apartments", "villas", "plots", "township",
    "sqft", "bhk", "2bhk", "3bhk", "builder", "developer", "residential",
    "flat", "apartment", "villa", "real estate", "property", "crore", "lakh",
]

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    ),
}


def detect_city(text: str) -> str:
    text_lower = text.lower()
    for city, keywords in CITY_PATTERNS.items():
        if any(kw in text_lower for kw in keywords):
            return city
    return "Other India"


def calculate_relevance(text: str) -> float:
    text_lower = text.lower()
    matched = sum(1 for kw in BUILDER_KEYWORDS if kw in text_lower)
    score = min(matched * 0.07, 0.55)
    for city_kws in CITY_PATTERNS.values():
        if any(kw in text_lower for kw in city_kws):
            score += 0.35
            break
    return min(round(score, 3), 1.0)


def parse_pub_date(date_str: str) -> str:
    try:
        dt = parsedate_to_datetime(date_str)
        return dt.astimezone(timezone.utc).isoformat()
    except Exception:
        return datetime.now(timezone.utc).isoformat()


def scrape_google_news(query: str) -> list:
    results = []
    try:
        params = {"q": query, "hl": "en-IN", "gl": "IN", "ceid": "IN:en"}
        resp = requests.get(RSS_BASE, params=params, headers=HEADERS, timeout=15)
        resp.raise_for_status()

        root = ET.fromstring(resp.content)
        channel = root.find("channel")
        if channel is None:
            return results

        for item in channel.findall("item")[:20]:
            title = (item.findtext("title") or "").strip()
            link = (item.findtext("link") or "").strip()
            description = re.sub(r"<[^>]+>", " ", item.findtext("description") or "").strip()
            description = re.sub(r"\s+", " ", description)
            pub_date = item.findtext("pubDate") or ""
            source_el = item.find("source")
            source = source_el.text.strip() if source_el is not None and source_el.text else "Google News"

            full_text = f"{title} {description}"
            relevance = calculate_relevance(full_text)
            if relevance < 0.1:
                continue

            item_id = hashlib.md5((link or title).encode()).hexdigest()
            city = detect_city(full_text)
            published_at = parse_pub_date(pub_date) if pub_date else datetime.now(timezone.utc).isoformat()

            results.append({
                "item_id": item_id,
                "source": source,
                "title": title,
                "summary": description[:300] if description != title else "",
                "url": link,
                "city": city,
                "published_at": published_at,
                "relevance_score": relevance,
                "query_tag": query[:50],
            })

    except Exception as e:
        logger.warning(f"Error fetching Google News for '{query[:40]}': {e}")

    return results


def run_scraper(db_insert_fn) -> int:
    new_count = 0
    logger.info(f"Starting Google News scrape across {len(SEARCH_QUERIES)} queries...")

    for query in SEARCH_QUERIES:
        try:
            items = scrape_google_news(query)
            for item in items:
                if db_insert_fn(**item):
                    new_count += 1
            logger.debug(f"Query '{query[:40]}' -> {len(items)} items")
        except Exception as e:
            logger.error(f"Unexpected error for query '{query}': {e}")
        time.sleep(1)

    logger.info(f"Scrape complete. {new_count} new opportunities added.")
    return new_count
