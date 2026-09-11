"""One-off helper: discover your Telegram chat_id.

Steps:
  1. Add TELEGRAM_BOT_TOKEN to your .env file.
  2. Open Telegram, find your bot, and send it any message (e.g. "hi").
  3. Run this script — it prints the chat_id to put in .env as TELEGRAM_CHAT_ID.
"""
import requests

from config import TELEGRAM_BOT_TOKEN


def main():
    if not TELEGRAM_BOT_TOKEN:
        print("Set TELEGRAM_BOT_TOKEN in your .env file first, then re-run this.")
        return

    resp = requests.get(
        f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/getUpdates", timeout=10
    )
    data = resp.json()

    chats = {}
    for update in data.get("result", []):
        msg = update.get("message")
        if msg:
            chat = msg["chat"]
            chats[chat["id"]] = chat.get("username") or chat.get("first_name") or chat.get("title")

    if not chats:
        print(
            "No messages found yet.\n"
            "Open Telegram, find your bot, send it any message, then run this script again."
        )
        return

    print("Chat IDs seen:")
    for cid, name in chats.items():
        print(f"  {cid}   ({name})")
    print("\nCopy the right one into .env as TELEGRAM_CHAT_ID=<id>")


if __name__ == "__main__":
    main()
