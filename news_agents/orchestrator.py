"""Multi-agent news pipeline.

Pipeline:
    1. Researcher agent   -> finds candidate news links for a topic
    2. Link-checker agent -> verifies each link actually resolves
    3. Summarizer agent   -> writes a short summary of each working
                              article using qwen3:0.6b via Ollama

Every stage reports progress through an optional on_progress(event) callback,
so the same pipeline can drive a CLI print, a web dashboard, or a scheduled
Telegram run without duplicating logic.

Usage:
    python orchestrator.py "topic here" --max 5
"""
import argparse
import datetime as dt

from agents.researcher import research_news
from agents.link_checker import check_links
from agents.summarizer import summarize_article
from config import MAX_ARTICLES


def run_pipeline(topic: str, max_results: int = MAX_ARTICLES, on_progress=None):
    """Run the full pipeline and return (results, broken).

    on_progress, if given, is called with a dict for every step:
      {"type": "stage_start", "stage": "researcher", "message": "..."}
      {"type": "article_found", "title": "...", "link": "..."}
      {"type": "link_checked", "title": "...", "working": bool, "status": int|None}
      {"type": "summary_start", "title": "..."}
      {"type": "summary_done", "title": "...", "summary": "...", "link": "..."}
      {"type": "stage_done", "stage": "...", "message": "..."}
      {"type": "pipeline_done", "topic": "...", "working_count": int, "broken_count": int}
    """

    def emit(event_type, **data):
        event = {"type": event_type, **data}
        if on_progress:
            try:
                on_progress(event)
            except Exception:
                pass
        print(f"[{event_type}] {data}")

    emit("stage_start", stage="researcher", message=f"Searching news for '{topic}'")
    articles = research_news(topic, max_results=max_results)
    for a in articles:
        emit("article_found", title=a["title"], link=a["link"])
    emit("stage_done", stage="researcher", message=f"Found {len(articles)} candidate articles")

    emit("stage_start", stage="link_checker", message="Verifying links")
    checked = check_links(articles)
    working = [a for a in checked if a["link_check"]["working"]]
    broken = [a for a in checked if not a["link_check"]["working"]]
    for a in checked:
        emit(
            "link_checked",
            title=a["title"],
            working=a["link_check"]["working"],
            status=a["link_check"].get("status_code"),
        )
    emit(
        "stage_done",
        stage="link_checker",
        message=f"{len(working)} working, {len(broken)} broken",
    )

    emit("stage_start", stage="summarizer", message="Writing summaries with qwen3:0.6b")
    results = []
    for article in working:
        emit("summary_start", title=article["title"])
        summary = summarize_article(article)
        enriched = {**article, "final_summary": summary}
        results.append(enriched)
        emit(
            "summary_done",
            title=article["title"],
            summary=summary,
            link=article["link_check"]["final_url"],
            source=article.get("source", ""),
        )
    emit("stage_done", stage="summarizer", message="Summaries complete")

    emit(
        "pipeline_done",
        topic=topic,
        working_count=len(results),
        broken_count=len(broken),
    )
    return results, broken


def render_markdown(topic: str, results: list[dict], broken: list[dict]) -> str:
    lines = [
        f"# News summary: {topic}",
        "",
        f"_Generated {dt.datetime.now().isoformat(timespec='seconds')}_",
        "",
    ]
    for r in results:
        lines.append(f"## {r['title']}")
        lines.append(f"- Source: {r.get('source', 'unknown')}")
        lines.append(f"- Link: {r['link_check']['final_url']}")
        lines.append("")
        lines.append(r["final_summary"])
        lines.append("")

    if broken:
        lines.append("## Skipped (broken links)")
        for b in broken:
            status = b["link_check"].get("status_code")
            error = b["link_check"].get("error")
            lines.append(f"- {b['title']} — {b['link']} (status: {status}, error: {error})")

    return "\n".join(lines)


def render_telegram_text(topic: str, results: list[dict], broken: list[dict]) -> str:
    """Plain-text version formatted for a Telegram message (no markdown syntax)."""
    header = f"News dispatch: {topic}"
    sub = f"{len(results)} stories"
    if broken:
        sub += f", {len(broken)} skipped"
    lines = [header, sub, ""]

    if not results:
        lines.append("No working articles found this time.")
        return "\n".join(lines)

    for i, r in enumerate(results, 1):
        lines.append(f"{i}. {r['title']}")
        lines.append(r["final_summary"])
        lines.append(r["link_check"]["final_url"])
        lines.append("")

    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description="Multi-agent news research pipeline")
    parser.add_argument("topic", help="Topic to research")
    parser.add_argument("--max", type=int, default=MAX_ARTICLES, help="Max articles to fetch")
    parser.add_argument("--out", default="news_report.md", help="Output markdown file path")
    args = parser.parse_args()

    results, broken = run_pipeline(args.topic, args.max)
    report = render_markdown(args.topic, results, broken)

    with open(args.out, "w", encoding="utf-8") as f:
        f.write(report)

    print(f"\nSaved report to {args.out}")


if __name__ == "__main__":
    main()
