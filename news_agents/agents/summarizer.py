"""Agent 3: Summarizer

Fetches best-effort article text and asks a local Ollama model
(qwen3:0.6b by default) to write a short factual summary.
"""
import sys
import os

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import requests
from bs4 import BeautifulSoup
from config import OLLAMA_HOST, OLLAMA_MODEL, REQUEST_TIMEOUT, SUMMARY_LANGUAGE

HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; NewsAgentBot/1.0)"}


def fetch_article_text(url: str, max_chars: int = 3000) -> str:
    """Best-effort extraction of visible paragraph text from a news page."""
    try:
        resp = requests.get(url, headers=HEADERS, timeout=REQUEST_TIMEOUT)
        resp.raise_for_status()
        soup = BeautifulSoup(resp.text, "html.parser")
        paragraphs = [p.get_text(" ", strip=True) for p in soup.find_all("p")]
        return " ".join(paragraphs)[:max_chars]
    except Exception:
        return ""


def call_ollama(prompt: str, system: str = "") -> str:
    """Send a chat request to the local Ollama server and return the reply text."""
    messages = []
    if system:
        messages.append({"role": "system", "content": system})
    messages.append({"role": "user", "content": prompt})

    resp = requests.post(
        f"{OLLAMA_HOST}/api/chat",
        json={"model": OLLAMA_MODEL, "messages": messages, "stream": False},
        timeout=120,
    )
    resp.raise_for_status()
    data = resp.json()
    return data.get("message", {}).get("content", "").strip()


def summarize_article(article: dict) -> str:
    """Produce a short (3-4 sentence) summary for a single article."""
    title = article.get("title", "")
    snippet = article.get("summary_snippet", "")
    url = article.get("link_check", {}).get("final_url", article.get("link", ""))

    body_text = fetch_article_text(url)
    source_text = body_text if len(body_text) > 200 else snippet

    system = (
        f"You are a concise, neutral news summarizer. Write a factual summary in "
        f"3-4 sentences using only the given text. Do not invent facts. No opinions. "
        f"Write the summary in {SUMMARY_LANGUAGE}, regardless of what language the "
        f"source text is in. Do not include any reasoning or thinking tags in your "
        f"output, just the summary itself."
    )
    prompt = (
        f"Headline: {title}\n\n"
        f"Article text (may be partial):\n{source_text}\n\n"
        f"Write a 3-4 sentence summary of this news article, in {SUMMARY_LANGUAGE}."
    )
    try:
        return call_ollama(prompt, system=system)
    except requests.exceptions.ConnectionError:
        return "[summary unavailable: could not connect to Ollama — is it running? (ollama serve)]"
    except Exception as e:
        return f"[summary unavailable: {e}]"


if __name__ == "__main__":
    fake_article = {
        "title": "Example headline",
        "summary_snippet": "Some example RSS snippet text about the topic.",
        "link": "https://example.com",
        "link_check": {"final_url": "https://example.com"},
    }
    print(summarize_article(fake_article))
