"""Agent 1: Researcher

Finds recent news articles for a given topic using Google News RSS
(no API key required). Returns candidate articles for the next agent
to validate.
"""
import sys
import os
from urllib.parse import quote_plus

import feedparser

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config import NEWS_LANGUAGE, NEWS_COUNTRY


def research_news(
    topic: str,
    max_results: int = 5,
    language: str = NEWS_LANGUAGE,
    country: str = NEWS_COUNTRY,
) -> list[dict]:
    """Search Google News RSS for a topic and return candidate articles.

    language/country select the Google News edition, e.g. ("en", "US") for
    English/US news or ("ar", "SA") for Arabic news out of Saudi Arabia.
    """
    query = quote_plus(topic)
    hl = f"{language}-{country}" if country else language
    ceid = f"{country}:{language}"
    feed_url = f"https://news.google.com/rss/search?q={query}&hl={hl}&gl={country}&ceid={ceid}"
    feed = feedparser.parse(feed_url)

    articles = []
    for entry in feed.entries[:max_results]:
        source = entry.get("source", {})
        articles.append({
            "title": entry.get("title", "").strip(),
            "link": entry.get("link", "").strip(),
            "published": entry.get("published", ""),
            "source": source.get("title", "") if isinstance(source, dict) else "",
            "summary_snippet": entry.get("summary", ""),
        })
    return articles


if __name__ == "__main__":
    import sys
    import json

    topic = sys.argv[1] if len(sys.argv) > 1 else "artificial intelligence"
    results = research_news(topic)
    print(json.dumps(results, indent=2))
