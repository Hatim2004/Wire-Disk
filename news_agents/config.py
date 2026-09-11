import os

from dotenv import load_dotenv

load_dotenv()

# Ollama (local LLM)
OLLAMA_HOST = os.environ.get("OLLAMA_HOST", "http://localhost:11434")
OLLAMA_MODEL = os.environ.get("OLLAMA_MODEL", "qwen3:0.6b")

MAX_ARTICLES = int(os.environ.get("MAX_ARTICLES", 5))
REQUEST_TIMEOUT = 10  # seconds, for link-checking and article fetching

# Telegram bot (get TELEGRAM_BOT_TOKEN from @BotFather — see README)
TELEGRAM_BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "")
TELEGRAM_CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "")

# News language — controls which edition of Google News is searched.
# Examples: English/US -> hl=en, gl=US | Arabic/Saudi Arabia -> hl=ar, gl=SA
NEWS_LANGUAGE = os.environ.get("NEWS_LANGUAGE", "en")
NEWS_COUNTRY = os.environ.get("NEWS_COUNTRY", "US")

# Language the summarizer writes in (a plain English name the model understands,
# e.g. "English" or "Arabic"). Independent of NEWS_LANGUAGE so you could, e.g.,
# search Arabic news but still get English summaries, or vice versa.
SUMMARY_LANGUAGE = os.environ.get("SUMMARY_LANGUAGE", "English")

# Weekly schedule
TIMEZONE = os.environ.get("TIMEZONE", "Asia/Riyadh")
DEFAULT_TOPIC = os.environ.get("DEFAULT_TOPIC", "AI")
TOPIC_REPLY_TIMEOUT = int(os.environ.get("TOPIC_REPLY_TIMEOUT", 300))  # 5 minutes
SCHEDULE_HOUR = int(os.environ.get("SCHEDULE_HOUR", 18))  # 6 PM
SCHEDULE_MINUTE = int(os.environ.get("SCHEDULE_MINUTE", 0))
SCHEDULE_DAY = os.environ.get("SCHEDULE_DAY", "thu")
