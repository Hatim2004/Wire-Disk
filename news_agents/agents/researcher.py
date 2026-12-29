"""Agent 1: Researcher

Finds recent news articles for a given topic using Google News RSS
(no API key required). Skips articles whose text can't be read (paywalled
or blocked) and moves on to the next one, so the list still fills up.
"""
import sys
import os
import re
from urllib.parse import quote_plus

import feedparser
from bs4 import BeautifulSoup

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
from config import NEWS_LANGUAGE, NEWS_COUNTRY
from link_checker import resolve_google_news
from summarizer import MIN_TEXT_CHARS, fetch_article_text

MAX_AGE = "1d"  # only news from the last day; use "7d" for a weekly dispatch
MAX_TRIES = 30  # how many articles to try before giving up


STOPWORDS = set(
    "a an and are as at by for from in is of on or s says say the to with new ai its it "
    "after over how why what will في من على إلى عن مع أن إن هذا هذه التي الذي بعد".split()
)


def headline_words(title: str, source: str = "") -> set[str]:
    """Meaningful words of a headline, without the trailing ' - Source'."""
    if source:
        title = title.removesuffix(f" - {source}")
    found = re.findall(r"\w+", title.lower())
    # crude singular, so "models" matches "model"
    return {w[:-1] if len(w) > 3 and w.endswith("s") else w for w in found if w not in STOPWORDS}


def same_story(a: dict, b: dict, threshold: float = 0.4) -> bool:
    """True if the shorter headline shares enough of its words with the other."""
    wa = headline_words(a["title"], a["source"])
    wb = headline_words(b["title"], b["source"])
    return bool(wa and wb) and len(wa & wb) / min(len(wa), len(wb)) >= threshold


def clean_snippet(html: str) -> str:
    """RSS summaries are HTML; return just the text."""
    return BeautifulSoup(html, "html.parser").get_text(" ", strip=True)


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
    query = quote_plus(f"{topic} when:{MAX_AGE}")
    hl = f"{language}-{country}" if country else language
    ceid = f"{country}:{language}"
    feed_url = f"https://news.google.com/rss/search?q={query}&hl={hl}&gl={country}&ceid={ceid}"
    feed = feedparser.parse(feed_url)

    articles = []
    tries = 0
    for entry in feed.entries:
        if len(articles) >= max_results or tries >= MAX_TRIES:
            break
        source = entry.get("source", {})
        article = {
            "title": entry.get("title", "").strip(),
            "link": entry.get("link", "").strip(),
            "published": entry.get("published", ""),
            "source": source.get("title", "") if isinstance(source, dict) else "",
            "summary_snippet": clean_snippet(entry.get("summary", "")),
        }
        if any(same_story(article, kept) for kept in articles):
            continue
        tries += 1
        real_url = resolve_google_news(article["link"])
        if not real_url:
            print(f"[skipped, link not decoded] {article['title']}", file=sys.stderr)
            continue
        body_text = fetch_article_text(real_url)
        if len(body_text) < MIN_TEXT_CHARS:
            print(f"[skipped, text not readable] {article['title']}", file=sys.stderr)
            continue
        articles.append({**article, "link": real_url, "body_text": body_text})
    return articles


if __name__ == "__main__":
    import sys
    import json

    topic = sys.argv[1] if len(sys.argv) > 1 else "artificial intelligence"
    results = research_news(topic)
    print(json.dumps(results, indent=2))