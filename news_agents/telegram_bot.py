"""Telegram bot helper.

Two jobs:
  - send_message / send_long_message: post the news dispatch to your chat
  - wait_for_reply: long-poll for a reply after asking "what topic this week?"

Uses raw HTTPS calls to the Bot API (no extra SDK needed).
"""
import time

import requests

from config import TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID

API_BASE = "https://api.telegram.org/bot{token}"

# Invisible marker between stories. Any text containing it is sent as separate
# messages, so every caller (dashboard, scheduler) gets one message per story.
STORY_BREAK = "\n\u2063\u2063\n"


def _api(method: str, **params) -> dict:
    if not TELEGRAM_BOT_TOKEN:
        raise RuntimeError("TELEGRAM_BOT_TOKEN is not set — add it to your .env file")
    url = f"{API_BASE.format(token=TELEGRAM_BOT_TOKEN)}/{method}"
    resp = requests.post(url, json=params, timeout=35)

    # Read Telegram's JSON body (with its "description" field) before raising,
    # so callers see the real reason instead of a bare "400 Client Error".
    try:
        data = resp.json()
    except ValueError:
        resp.raise_for_status()
        raise RuntimeError(f"Telegram API returned non-JSON response on {method}: {resp.text[:300]}")

    if not data.get("ok"):
        description = data.get("description", "unknown error")
        raise RuntimeError(f"Telegram API error on {method} ({resp.status_code}): {description}")

    return data["result"]


def send_message(text: str, chat_id: str | None = None) -> dict:
    chat_id = chat_id or TELEGRAM_CHAT_ID
    if not chat_id:
        raise RuntimeError("TELEGRAM_CHAT_ID is not set — add it to your .env file")
    if STORY_BREAK in text:
        errors = send_stories(text.split(STORY_BREAK), chat_id=chat_id)
        if errors:
            raise RuntimeError("; ".join(errors))
        return {}
    return _api("sendMessage", chat_id=chat_id, text=text)


def send_long_message(text: str, chat_id: str | None = None, chunk_size: int = 3500):
    """Telegram caps messages at 4096 chars; split long reports into chunks."""
    if not text:
        return
    if STORY_BREAK in text:
        send_message(text, chat_id=chat_id)
        return
    for i in range(0, len(text), chunk_size):
        send_message(text[i:i + chunk_size], chat_id=chat_id)


def send_stories(messages: list[str], chat_id: str | None = None, delay: float = 1.0) -> list[str]:
    """Send each story as its own message.

    One failed message doesn't stop the rest. Returns the error texts.
    """
    errors = []
    for i, text in enumerate(messages):
        if i:
            time.sleep(delay)  # Telegram allows about one message per second per chat
        try:
            send_long_message(text, chat_id=chat_id)
        except Exception as e:
            errors.append(f"message {i + 1}: {e}")
    return errors


def _get_updates(offset: int | None = None, timeout: int = 25) -> list:
    params = {"timeout": timeout}
    if offset is not None:
        params["offset"] = offset
    return _api("getUpdates", **params)


def _latest_update_id() -> int:
    """One quick, non-blocking call to find the newest existing update_id,
    so wait_for_reply only reacts to messages sent AFTER this point."""
    updates = _get_updates(offset=-1, timeout=0)  # -1 = only the newest update
    return updates[-1]["update_id"] if updates else 0


def wait_for_reply(chat_id: str | None = None, timeout_seconds: int = 300) -> str | None:
    """Long-poll Telegram for a text reply from chat_id.

    Returns the reply text, or None if nothing arrives within timeout_seconds.
    """
    chat_id = str(chat_id or TELEGRAM_CHAT_ID)
    offset = _latest_update_id() + 1
    deadline = time.time() + timeout_seconds

    while time.time() < deadline:
        remaining = max(1, int(deadline - time.time()))
        poll_timeout = min(25, remaining)
        try:
            updates = _get_updates(offset=offset, timeout=poll_timeout)
        except requests.RequestException:
            time.sleep(2)
            continue

        for u in updates:
            offset = u["update_id"] + 1
            msg = u.get("message") or {}
            if str(msg.get("chat", {}).get("id")) == chat_id:
                text = msg.get("text")
                if text:
                    return text.strip()

    return None


if __name__ == "__main__":
    send_message("Test message from the news agent pipeline.")
    print("Sent. Waiting up to 60s for a reply...")
    reply = wait_for_reply(timeout_seconds=60)
    print("Reply:", reply if reply else "(none received)")