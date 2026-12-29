"""Agent 2: Link Checker

Verifies that a news URL actually resolves and is reachable before
we bother summarizing it. Google News RSS links don't redirect over plain
HTTP (the redirect happens in JavaScript), so we decode them first to get
the publisher's real URL.
"""
import sys
import os

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import requests
from googlenewsdecoder import gnewsdecoder
from config import REQUEST_TIMEOUT

HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; NewsAgentBot/1.0)"}


def resolve_google_news(url: str) -> str | None:
    """Turn a news.google.com link into the publisher's URL (None on failure)."""
    if "news.google.com" not in url:
        return url
    try:
        decoded = gnewsdecoder(url, interval=1)
        return decoded.get("decoded_url")
    except Exception:
        return None


def check_link(url: str) -> dict:
    """Check whether a URL is reachable, following redirects.

    Tries HEAD first (cheap), falls back to GET since many news sites
    don't support HEAD properly.
    """
    result = {"url": url, "working": False, "status_code": None, "final_url": url, "error": None}
    real_url = resolve_google_news(url)
    if not real_url:
        result["error"] = "could not decode Google News link"
        return result
    url = result["final_url"] = real_url
    try:
        resp = requests.head(url, headers=HEADERS, timeout=REQUEST_TIMEOUT, allow_redirects=True)
        if resp.status_code >= 400 or resp.status_code == 405:
            resp = requests.get(
                url, headers=HEADERS, timeout=REQUEST_TIMEOUT, allow_redirects=True, stream=True
            )
        result["status_code"] = resp.status_code
        result["final_url"] = resp.url
        result["working"] = resp.status_code < 400
    except requests.RequestException as e:
        result["error"] = str(e)
    return result


def check_links(articles: list[dict]) -> list[dict]:
    """Check a list of article dicts (each with a 'link' key)."""
    checked = []
    for article in articles:
        link_status = check_link(article["link"])
        checked.append({**article, "link_check": link_status})
    return checked


if __name__ == "__main__":
    import json

    url = sys.argv[1] if len(sys.argv) > 1 else "https://www.reuters.com"
    print(json.dumps(check_link(url), indent=2))