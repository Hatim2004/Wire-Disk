# Wire Desk — Multi-Agent News Pipeline (Ollama + Qwen3 0.6B + Telegram)

Three agents chained together, run from a live web dashboard, with a weekly
Telegram dispatch.

```
                 ┌──────────────────────────────────────────┐
                 │              WEB DASHBOARD                │
                 │   live pipeline status · activity log ·   │
                 │   result cards  (http://localhost:5000)   │
                 └──────────────────────────────────────────┘
                                    ▲  progress events (SSE)
                                    │
   topic ──▶ [1] Researcher ──▶ [2] Link Checker ──▶ [3] Summarizer ──▶ report
              Google News RSS      HTTP check          qwen3:0.6b
                                                         via Ollama
                                    │
                                    ▼
                         Telegram bot (sends report)

  Every Thursday 18:00 (Asia/Riyadh):
    bot asks "what topic this week?" on Telegram
      → reply within 5 min → use that topic
      → no reply → use default topic "AI"
    → runs the pipeline above → sends the summary to Telegram
```

## 1. Prerequisites

- Python 3.10+
- [Ollama](https://ollama.com) installed and running, with the model pulled:

```bash
ollama pull qwen3:0.6b
ollama serve
```

## 2. Install

```bash
cd news_agents
pip install -r requirements.txt
cp .env.example .env
```

## 3. Set up the Telegram bot

### Get a bot token from BotFather
1. Open Telegram, search for **@BotFather**, and start a chat.
2. Send `/newbot` and follow the prompts (choose a name and a username ending in `bot`).
3. BotFather replies with a token that looks like `123456789:AAH...`.
4. Open `.env` (the file you copied from `.env.example`) and paste it in:

   ```
   TELEGRAM_BOT_TOKEN=123456789:AAH...your_token_here
   ```

   **This is where the token goes — the `TELEGRAM_BOT_TOKEN` line in `.env`.**
   Never commit `.env` or share the token; anyone with it can control your bot.

### Get your chat_id
1. In Telegram, open your new bot and send it any message (e.g. "hi") so it has
   something to see.
2. Run:
   ```bash
   python get_chat_id.py
   ```
3. It prints your chat_id — copy it into `.env`:
   ```
   TELEGRAM_CHAT_ID=123456789
   ```

## 4. Run the dashboard

```bash
python app.py
```

Open **http://localhost:5000**. From there you can:
- Type a topic and click **Run now** to trigger the pipeline manually and watch
  it move through Research → Verify links → Summarize live.
- Tick **Send result to Telegram** to also push that run's summary to your chat.
- See the weekly schedule and default topic in the side panel.

Leave this process running (or run it as a background service — see §6) for the
Thursday schedule to actually fire.

## 5. How the weekly run works

At the configured time (default **Thursday 18:00, Asia/Riyadh**):
1. The bot sends you a Telegram message asking what topic to cover this week.
2. If you reply within **5 minutes**, that reply becomes the topic.
3. If you don't reply in time, it falls back to the default topic (**AI**).
4. The pipeline runs (visible live on the dashboard) and the finished summary
   is sent back to you on Telegram.

Change the schedule or default topic in `.env`:

```
DEFAULT_TOPIC=AI
TOPIC_REPLY_TIMEOUT=300      # seconds to wait for a topic reply
SCHEDULE_DAY=thu
SCHEDULE_HOUR=18
SCHEDULE_MINUTE=0
TIMEZONE=Asia/Riyadh
```

## 6. Keeping it running (optional)

The scheduler only fires while `app.py` is running. To keep it alive in the
background on Linux/macOS:

```bash
nohup python app.py > wire_desk.log 2>&1 &
```

Or set it up as a `systemd` service / run it inside `tmux` / `screen` if you
want it to survive reboots and terminal closes.

## 7. Changing the LLM

Just edit `OLLAMA_MODEL` in `.env` to any model you've pulled with Ollama:

```
OLLAMA_MODEL=qwen3:4b
```

```bash
ollama pull qwen3:4b
```

Restart `app.py` afterward. Nothing else in the code needs to change — bigger
models are slower per summary but noticeably better at instruction-following
and multilingual output (see below).

## 8. Arabic news & summaries

Three settings in `.env` control this:

```
NEWS_LANGUAGE=ar
NEWS_COUNTRY=SA
SUMMARY_LANGUAGE=Arabic
```

- `NEWS_LANGUAGE` / `NEWS_COUNTRY` pick the Google News edition the researcher
  searches (e.g. `ar` / `SA` for Arabic news out of Saudi Arabia). You can use
  any two-letter language and country code Google News supports.
- `SUMMARY_LANGUAGE` tells the summarizer agent what language to *write* in —
  it's independent of `NEWS_LANGUAGE`, so you could search Arabic sources but
  still get English summaries, or vice versa. Use a plain language name the
  model understands, e.g. `Arabic`, `English`, `French`.

The dashboard already renders article titles and summaries with automatic
text direction (`dir="auto"`), so Arabic text displays right-to-left
correctly even though the page layout itself stays left-to-right.

**On quality:** qwen3:0.6b is a very small model, and its Arabic output can be
inconsistent — sentence fragments, occasional code-switching into English, or
dropped words. If Arabic summaries look rough, this is the main place to
spend a bigger model (`qwen3:4b` or `qwen3:8b`); multilingual instruction-
following improves substantially with size, more than most other qwen3
capabilities do.

## 9. Notes on Qwen3 0.6B

- It's tiny — fast and cheap, but keep prompts short (the summarizer already
  truncates article text to ~3000 characters).
- It may occasionally wrap output in `<think>` tags. If that shows up in
  summaries, add `"/no_think"` to the end of the prompt in
  `agents/summarizer.py`, or strip `<think>...</think>` before saving.
- To use a bigger model, just change `OLLAMA_MODEL` in `.env` (e.g.
  `qwen3:4b`) — nothing else needs to change.

## 10. Files

```
news_agents/
├── agents/
│   ├── researcher.py     # Agent 1 — Google News RSS search
│   ├── link_checker.py   # Agent 2 — verifies links resolve
│   └── summarizer.py     # Agent 3 — qwen3:0.6b via Ollama
├── templates/
│   └── index.html        # live dashboard (SSE-driven)
├── app.py                # Flask app: dashboard + manual trigger + SSE
├── scheduler.py           # weekly Thursday job (Telegram Q&A + pipeline)
├── telegram_bot.py         # send_message / wait_for_reply helpers
├── get_chat_id.py           # one-off script to find your chat_id
├── orchestrator.py          # pipeline logic shared by CLI, web, and scheduler
├── config.py                 # all settings, loaded from .env
├── requirements.txt
├── .env.example
└── README.md
```

Each agent and the orchestrator are also runnable standalone for testing:

```bash
python agents/researcher.py "electric vehicles"
python agents/link_checker.py "https://www.bbc.com"
python orchestrator.py "AI" --max 5      # CLI run, writes news_report.md
python telegram_bot.py                    # sends a test message, waits for a reply
```
