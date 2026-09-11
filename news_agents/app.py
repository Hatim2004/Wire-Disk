"""Web dashboard: shows the pipeline running live, lets you trigger a run
manually, and displays the finished summaries. Also hosts the weekly
scheduler (Thursday 18:00 by default) in the background.

Run with:  python app.py
Then open: http://localhost:5000
"""
import json
import queue
import threading
import time

from flask import Flask, Response, jsonify, render_template, request

from config import DEFAULT_TOPIC, TIMEZONE, SCHEDULE_DAY, SCHEDULE_HOUR, SCHEDULE_MINUTE
from orchestrator import run_pipeline, render_markdown, render_telegram_text
from telegram_bot import send_long_message

app = Flask(__name__)

# --- simple in-memory pub/sub for Server-Sent Events -----------------------

_subscribers: list[queue.Queue] = []
_subscribers_lock = threading.Lock()

state = {
    "running": False,
    "last_topic": None,
    "last_report_md": None,
    "last_run_time": None,
}
_state_lock = threading.Lock()


def broadcast(event: dict):
    data = json.dumps(event)
    with _subscribers_lock:
        dead = []
        for q in _subscribers:
            try:
                q.put_nowait(data)
            except Exception:
                dead.append(q)
        for d in dead:
            _subscribers.remove(d)


def set_state(**kwargs):
    with _state_lock:
        state.update(kwargs)
        state["last_run_time"] = time.time()


# --- routes ------------------------------------------------------------

@app.route("/")
def index():
    return render_template(
        "index.html",
        default_topic=DEFAULT_TOPIC,
        timezone=TIMEZONE,
        schedule_label=f"{SCHEDULE_DAY.capitalize()} {SCHEDULE_HOUR:02d}:{SCHEDULE_MINUTE:02d}",
    )


@app.route("/api/events")
def events():
    def stream():
        q = queue.Queue()
        with _subscribers_lock:
            _subscribers.append(q)
        try:
            with _state_lock:
                snapshot = {"type": "state", **state}
            yield f"data: {json.dumps(snapshot)}\n\n"
            while True:
                data = q.get()
                yield f"data: {data}\n\n"
        finally:
            with _subscribers_lock:
                if q in _subscribers:
                    _subscribers.remove(q)

    return Response(stream(), mimetype="text/event-stream")


@app.route("/api/run", methods=["POST"])
def api_run():
    if state["running"]:
        return jsonify({"error": "A run is already in progress"}), 409

    payload = request.get_json(silent=True) or {}
    topic = (payload.get("topic") or DEFAULT_TOPIC).strip() or DEFAULT_TOPIC
    send_to_telegram = bool(payload.get("send_to_telegram", False))

    threading.Thread(target=_run_and_broadcast, args=(topic, send_to_telegram), daemon=True).start()
    return jsonify({"status": "started", "topic": topic})


def _run_and_broadcast(topic: str, send_to_telegram: bool):
    set_state(running=True)
    broadcast({"type": "run_start", "topic": topic})
    try:
        results, broken = run_pipeline(topic, on_progress=broadcast)
        report_md = render_markdown(topic, results, broken)
        set_state(last_topic=topic, last_report_md=report_md)
        broadcast({"type": "pipeline_finished", "report_md": report_md, "topic": topic})

        if send_to_telegram:
            try:
                text = render_telegram_text(topic, results, broken)
                send_long_message(text)
                broadcast({"type": "telegram_sent"})
            except Exception as e:
                broadcast({"type": "error", "message": f"Telegram send failed: {e}"})
    except Exception as e:
        broadcast({"type": "error", "message": str(e)})
    finally:
        set_state(running=False)


@app.route("/api/status")
def api_status():
    with _state_lock:
        return jsonify(state)


if __name__ == "__main__":
    from scheduler import start_scheduler

    start_scheduler(
        broadcast_fn=broadcast,
        run_pipeline_fn=run_pipeline,
        render_markdown_fn=render_markdown,
        set_state_fn=set_state,
    )
    app.run(host="0.0.0.0", port=5000, debug=False)
