"""Localized step counters shared by the sidebar and the background task list."""

from video_ai_studio.services.progress import format_duration


def step_details(meter, state, now, text):
    elapsed = format_duration(meter.elapsed(now)) if meter.known else "—"
    if state == "skipped":
        return text("step_progress.skipped")
    if state == "done":
        return text("step_progress.done", elapsed=elapsed)
    percent = meter.percent
    if state in {"error", "cancelled"} or meter.state in {"error", "cancelled"}:
        return text("step_progress.stopped", percent=percent, elapsed=elapsed)
    if meter.state != "running":
        return text("step_progress.waiting")
    if meter.waiting:
        return text("step_progress.resource", percent=percent, elapsed=elapsed)
    remaining = meter.remaining(now)
    estimate = (
        text("step_progress.estimate", remaining=format_duration(remaining))
        if remaining is not None
        else text("step_progress.calculating")
    )
    return text("step_progress.running", percent=percent, elapsed=elapsed, estimate=estimate)
