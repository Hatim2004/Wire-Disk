"""Weekly scheduler.

Every Thursday at 18:00 (Asia/Riyadh by default):
  1. Ask on Telegram what topic this week's dispatch should cover.
  2. Wait up to 5 minutes for a reply. No reply -> fall back to DEFAULT_TOPIC ("AI").
  3. Run the 3-agent pipeline (progress is broadcast to the dashboard too).
  4. Send the finished summary back to Telegram.
"""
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
from telegram_bot import send_message, wait_for_reply, send_long_message
from orchestrator import render_telegram_text


def thursday_job(broadcast_fn, run_pipeline_fn, render_markdown_fn, set_state_fn=None):
    broadcast_fn({"type": "schedule_trigger", "message": "Weekly dispatch triggered"})

    question = (
        f"It's dispatch day. What topic do you want this week's news on?\n"
        f"Reply within {TOPIC_REPLY_TIMEOUT // 60} minutes, or I'll default to: {DEFAULT_TOPIC}."
    )
    try:
        send_message(question)
        broadcast_fn({"type": "telegram_question_sent", "message": question})
    except Exception as e:
        broadcast_fn({"type": "error", "message": f"Could not reach Telegram: {e}"})

    broadcast_fn({"type": "waiting_for_reply", "timeout_seconds": TOPIC_REPLY_TIMEOUT})
    reply = wait_for_reply(timeout_seconds=TOPIC_REPLY_TIMEOUT)
    topic = reply if reply else DEFAULT_TOPIC
    broadcast_fn({
        "type": "topic_selected",
        "topic": topic,
        "source": "telegram_reply" if reply else "default",
    })

    results, broken = run_pipeline_fn(topic, on_progress=broadcast_fn)
    report_md = render_markdown_fn(topic, results, broken)

    if set_state_fn:
        set_state_fn(topic=topic, report_md=report_md)

    broadcast_fn({"type": "pipeline_finished", "report_md": report_md, "topic": topic})

    text = render_telegram_text(topic, results, broken)
    try:
        send_long_message(text)
        broadcast_fn({"type": "telegram_sent"})
    except Exception as e:
        broadcast_fn({"type": "error", "message": f"Could not send Telegram report: {e}"})


def start_scheduler(broadcast_fn, run_pipeline_fn, render_markdown_fn, set_state_fn=None):
    scheduler = BackgroundScheduler(timezone=TIMEZONE)
    scheduler.add_job(
        thursday_job,
        trigger=CronTrigger(day_of_week=SCHEDULE_DAY, hour=SCHEDULE_HOUR, minute=SCHEDULE_MINUTE),
        args=[broadcast_fn, run_pipeline_fn, render_markdown_fn, set_state_fn],
        id="weekly_dispatch",
        replace_existing=True,
        misfire_grace_time=3600,
    )
    scheduler.start()
    return scheduler
