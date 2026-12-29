"""Agent 3: Summarizer

Fetches best-effort article text and asks a local Ollama model
(OLLAMA_MODEL in config.py) to write a short factual summary.
"""
import sys
import os

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import requests
import trafilatura
from config import OLLAMA_HOST, OLLAMA_MODEL, REQUEST_TIMEOUT, SUMMARY_LANGUAGE

HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; NewsAgentBot/1.0)"}
MIN_TEXT_CHARS = 400  # with less than this, a model only pads out the headline


def fetch_article_text(url: str, max_chars: int = 8000) -> str:
    """Best-effort extraction of the article body, without menus and ads."""
    try:
        resp = requests.get(url, headers=HEADERS, timeout=REQUEST_TIMEOUT)
        resp.raise_for_status()
        return (trafilatura.extract(resp.content) or "")[:max_chars]
    except Exception:
        return ""


def strip_thinking(content: str) -> str:
    """Remove model reasoning, including when a <think> tag is missing its pair."""
    if "</think>" in content:  # the opening tag is often missing, so cut at the last close
        content = content.rsplit("</think>", 1)[1]
    content = content.split("<think>", 1)[0]  # opened but never closed
    return content.strip()


def call_ollama(prompt: str, system: str = "") -> str:
    """Send a chat request to the local Ollama server and return the reply text."""
    messages = []
    if system:
        messages.append({"role": "system", "content": system})
    messages.append({"role": "user", "content": prompt})

    resp = requests.post(
        f"{OLLAMA_HOST}/api/chat",
        json={
            "model": OLLAMA_MODEL,
            "messages": messages,
            "stream": False,
            "think": False,
            "options": {"temperature": 0.2, "num_ctx": 8192},
        },
        timeout=300,
    )
    resp.raise_for_status()
    data = resp.json()
    content = data.get("message", {}).get("content", "")
    return strip_thinking(content)


def summarize_article(article: dict) -> str:
    """Produce a short (2-3 sentence) summary for a single article."""
    title = article.get("title", "")
    snippet = article.get("summary_snippet", "")
    url = article.get("link_check", {}).get("final_url", article.get("link", ""))

    body_text = article.get("body_text") or fetch_article_text(url)
    source_text = body_text if len(body_text) >= MIN_TEXT_CHARS else snippet
    if len(source_text) < MIN_TEXT_CHARS:
        return "[no summary: could not read the article, it may be paywalled or blocked]"

    system = (
        f"You are a concise, neutral news summarizer. Write a factual summary in "
        f"2-3 sentences using only the given text: who, what, key numbers, and why it "
        f"matters. Do not invent facts. No opinions. Do not repeat the headline, and "
        f"never mention 'the article' or 'the source'. "
        f"Write the summary in {SUMMARY_LANGUAGE}, regardless of what language the "
        f"source text is in. Do not include any reasoning or thinking tags in your "
        f"output, just the summary itself."
    )
    prompt = (
        f"Headline: {title}\n\n"
        f"Text (may be partial):\n{source_text}\n\n"
        f"Write a 2-3 sentence summary of this news story, in {SUMMARY_LANGUAGE}."
    )
    try:
        summary = call_ollama(prompt, system=system)
        return summary or "[summary unavailable: the model returned only reasoning]"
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