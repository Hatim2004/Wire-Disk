"""News dispatch scheduler.

At the time set in config.py (SCHEDULE_DAY / SCHEDULE_HOUR / SCHEDULE_MINUTE):
  1. Ask on Telegram what topic the dispatch should cover.
  2. Wait TOPIC_REPLY_TIMEOUT seconds. No reply -> fall back to DEFAULT_TOPIC.
  3. Run the 3-agent pipeline (progress is broadcast to the dashboard too).
  4. Send each story to Telegram as its own message.

SCHEDULE_DAY = "*" means every day; "thu" means Thursdays only.

Run it without the dashboard:
    python scheduler.py                    keep running and send on schedule
    python scheduler.py --now              send one dispatch now, then exit
    python scheduler.py --now --topic AI   same, without asking for a topic
"""
import argparse
import sys
import time
import traceback

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger

from config import (
    TIMEZONE,
    DEFAULT_TOPIC,
    TOPIC_REPLY_TIMEOUT,
    SCHEDULE_HOUR,
    SCHEDULE_MINUTE,
    SCHEDULE_DAY,
)
from telegram_bot import send_message, send_stories, wait_for_reply
from orchestrator import render_markdown, render_telegram_messages, run_pipeline


def ask_for_topic(broadcast) -> str:
    """Ask on Telegram; any problem or silence falls back to DEFAULT_TOPIC."""
    question = (
        f"It's dispatch time. What topic do you want news on?\n"
        f"Reply within {TOPIC_REPLY_TIMEOUT // 60} minutes, or I'll default to: {DEFAULT_TOPIC}."
    )
    reply = None
    try:
        send_message(question)
        broadcast({"type": "telegram_question_sent", "message": question})
        broadcast({"type": "waiting_for_reply", "timeout_seconds": TOPIC_REPLY_TIMEOUT})
        reply = wait_for_reply(timeout_seconds=TOPIC_REPLY_TIMEOUT)
    except Exception as e:
        broadcast({"type": "error", "message": f"Could not ask for a topic on Telegram: {e}"})

    topic = reply or DEFAULT_TOPIC
    broadcast({
        "type": "topic_selected",
        "topic": topic,
        "source": "telegram_reply" if reply else "default",
    })
    return topic


def dispatch_job(broadcast_fn, run_pipeline_fn, render_markdown_fn, set_state_fn=None, topic=None) -> bool:
    """Run one dispatch. Returns True if every message was sent."""

    def broadcast(event):
        # A dashboard problem must never stop the dispatch.
        try:
            broadcast_fn(event)
        except Exception as e:
            print(f"[scheduler] dashboard update failed: {e}")

    print("[scheduler] dispatch started")
    broadcast({"type": "schedule_trigger", "message": "Scheduled dispatch triggered"})
    try:
        topic = topic or ask_for_topic(broadcast)
        results, broken = run_pipeline_fn(topic, on_progress=broadcast)
        report_md = render_markdown_fn(topic, results, broken)
        if set_state_fn:
            set_state_fn(topic=topic, report_md=report_md)
        broadcast({"type": "pipeline_finished", "report_md": report_md, "topic": topic})

        errors = send_stories(render_telegram_messages(topic, results))
    except Exception as e:
        traceback.print_exc()
        broadcast({"type": "error", "message": f"Dispatch failed: {e}"})
        try:
            send_message(f"News dispatch failed: {e}")
        except Exception:
            pass
        return False

    if errors:
        print(f"[scheduler] Telegram errors: {errors}")
        broadcast({"type": "error", "message": f"Could not send Telegram report: {'; '.join(errors)}"})
        return False
    broadcast({"type": "telegram_sent"})
    print("[scheduler] dispatch sent")
    return True


def start_scheduler(broadcast_fn, run_pipeline_fn, render_markdown_fn, set_state_fn=None):
    """Start the schedule in the background. It lives only as long as this program does."""
    scheduler = BackgroundScheduler(timezone=TIMEZONE)
    job = scheduler.add_job(
        dispatch_job,
        trigger=CronTrigger(
            day_of_week=SCHEDULE_DAY, hour=SCHEDULE_HOUR, minute=SCHEDULE_MINUTE, timezone=TIMEZONE
        ),
        args=[broadcast_fn, run_pipeline_fn, render_markdown_fn, set_state_fn],
        id="news_dispatch",
        replace_existing=True,
        coalesce=True,
        misfire_grace_time=3600,
    )
    scheduler.start()
    print(f"[scheduler] next dispatch: {job.next_run_time}")
    return scheduler


def main():
    parser = argparse.ArgumentParser(description="News dispatch scheduler")
    parser.add_argument("--now", action="store_true", help="Send one dispatch now, then exit")
    parser.add_argument("--topic", help="Topic to use with --now, instead of asking on Telegram")
    args = parser.parse_args()
    if args.topic and not args.now:
        parser.error("--topic only works together with --now")

    def ignore(event):
        pass

    if args.now:
        sys.exit(0 if dispatch_job(ignore, run_pipeline, render_markdown, topic=args.topic) else 1)

    scheduler = start_scheduler(ignore, run_pipeline, render_markdown)
    print("[scheduler] keep this window open. Press Ctrl+C to stop.")
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        scheduler.shutdown(wait=False)


if __name__ == "__main__":
    main()