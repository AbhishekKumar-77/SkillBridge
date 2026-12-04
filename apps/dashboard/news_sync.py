"""Live Daily News Sync Service for the Karmayogi Newsroom (KARMApatra)."""
import html
import logging
import re
import sys
import urllib.request
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime
from typing import Optional

from django.db import transaction
from django.utils import timezone

from .models import NewsItem

logger = logging.getLogger(__name__)

RSS_FEEDS = [
    (
        "https://news.google.com/rss/search?q=Mission+Karmayogi+OR+iGOT+Karmayogi+India&hl=en-IN&gl=IN&ceid=IN:en",
        NewsItem.Category.GOVERNANCE,
    ),
    (
        "https://news.google.com/rss/search?q=Digital+India+AI+Governance+OR+NIC+technology+skills&hl=en-IN&gl=IN&ceid=IN:en",
        NewsItem.Category.TECH,
    ),
]

THEMES = [
    NewsItem.AccentTheme.COBALT,
    NewsItem.AccentTheme.SAFFRON,
    NewsItem.AccentTheme.TEAL,
    NewsItem.AccentTheme.INDIGO,
]


def _strip_html(raw: str) -> str:
    text = html.unescape(raw or "")
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def fetch_rss_items(url: str, default_category: str, limit: int = 4) -> list[dict]:
    """Fetch and parse live RSS items from Google News India RSS."""
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 SkillBridge/1.0"})
    xml_bytes = urllib.request.urlopen(req, timeout=8).read()
    root = ET.fromstring(xml_bytes)

    results: list[dict] = []
    for item in root.findall(".//item")[:limit]:
        raw_title = (item.findtext("title") or "").strip()
        link = (item.findtext("link") or "https://igotkarmayogi.gov.in/").strip()
        pub_raw = (item.findtext("pubDate") or "").strip()
        source_el = item.find("source")
        source_name = (source_el.text if source_el is not None and source_el.text else "India News Desk").strip()

        # Google News titles often end with " - Publisher"
        clean_title = raw_title
        if " - " in raw_title:
            parts = raw_title.rsplit(" - ", 1)
            clean_title = parts[0].strip()
            if not source_el:
                source_name = parts[1].strip()

        desc = _strip_html(item.findtext("description") or "")
        if not desc or desc == raw_title:
            desc = f"Live briefing from {source_name}: {clean_title}"

        pub_date = timezone.localdate()
        if pub_raw:
            try:
                pub_date = parsedate_to_datetime(pub_raw).date()
            except Exception:
                pass

        # Build concise "What's Inside" highlights from title/source/category
        cat_label = dict(NewsItem.Category.choices).get(default_category, "Mission Karmayogi")
        highlights = "\n".join(
            [
                f"Source: {source_name}",
                f"Focus: {cat_label}",
                clean_title[:68],
                f"Updated: {pub_date.strftime('%d %b %Y')}",
            ]
        )

        results.append(
            {
                "title": clean_title[:195],
                "source_name": source_name[:115],
                "source_url": link[:495],
                "category": default_category,
                "published_date": pub_date,
                "summary": desc[:310],
                "highlights": highlights,
                "full_article": (
                    f"{desc}\n\nPublished by {source_name} on {pub_date.strftime('%d %B %Y')}. "
                    f"Click 'Read Full Story' below to view the complete official report."
                ),
            }
        )
    return results


@transaction.atomic
def sync_live_daily_news(force: bool = False) -> int:
    """
    Sync live daily news into NewsItem.
    If force=False, skips network fetch if today's live news was already synced.
    Returns number of live articles synced.
    """
    today = timezone.localdate()
    if not force and NewsItem.objects.filter(is_live=True, published_date=today).exists():
        return 0

    fetched: list[dict] = []
    for feed_url, cat in RSS_FEEDS:
        try:
            fetched.extend(fetch_rss_items(feed_url, cat, limit=4))
        except Exception as exc:
            logger.warning("Live news RSS fetch failed for %s: %s", feed_url, exc)

    if not fetched:
        return 0

    # Remove old static mock items once live news is successfully fetched
    NewsItem.objects.filter(is_live=False).delete()

    created_count = 0
    for idx, item in enumerate(fetched):
        theme = THEMES[idx % len(THEMES)]
        NewsItem.objects.update_or_create(
            title=item["title"],
            defaults={
                "edition_label": f"LIVE • {item['source_name'].upper()[:26]}",
                "category": item["category"],
                "accent_theme": theme,
                "summary": item["summary"],
                "highlights": item["highlights"],
                "full_article": item["full_article"],
                "source_name": item["source_name"],
                "source_url": item["source_url"],
                "published_date": item["published_date"],
                "is_live": True,
                "is_published": True,
            },
        )
        created_count += 1
    return created_count


def ensure_todays_live_news() -> Optional[int]:
    """Auto-sync today's live news on page load (skipped during unit tests)."""
    if "test" in sys.argv:
        return None
    try:
        return sync_live_daily_news(force=False)
    except Exception as exc:
        logger.warning("Auto news sync skipped: %s", exc)
        return None
