"""Per-step active clocks and estimates based only on observed work, without Qt."""

import math
from dataclasses import dataclass
from time import monotonic

from video_ai_studio.domain.workflow import STEPS, Progress


@dataclass
class StepMeter:
    state: str = "waiting"
    percent: int = 0
    seconds: float = 0.0
    started: float | None = None
    waiting: bool = False
    known: bool = False
    baseline: tuple[float, int] | None = None
    last_advance: float | None = None
    estimate_after: float = 1.0
    stale_after: float | None = None

    def elapsed(self, now: float) -> float:
        return self.seconds + (max(0.0, now - self.started) if self.started is not None else 0)

    def freeze(self, now: float) -> None:
        self.seconds = self.elapsed(now)
        self.started = None

    def remaining(self, now: float) -> int | None:
        if self.state != "running" or self.waiting or self.baseline is None:
            return None
        seconds, percent = self.baseline
        spent, advanced = self.elapsed(now) - seconds, self.percent - percent
        if spent < self.estimate_after or advanced <= 0:
            return None
        if self.stale_after is not None and (
            self.last_advance is None or self.elapsed(now) - self.last_advance >= self.stale_after
        ):
            return None
        return max(1, math.ceil(spent * (100 - self.percent) / advanced))


class StepTracker:
    def __init__(self, clock=monotonic):
        self.clock = clock
        self.steps = {
            step: StepMeter(estimate_after=30, stale_after=15)
            if step == "transcribe"
            else StepMeter()
            for step in STEPS
        }

    def observe(self, event: Progress) -> None:
        if event.stage not in self.steps:
            return
        now = self.clock()
        meter = self.steps[event.stage]
        meter.state = event.state
        meter.waiting = event.waiting
        if event.state == "running" and not event.waiting:
            if meter.started is None:
                meter.started = now
            # Whisper yields several cues together after an expensive native window.
            # Include time spent waiting for that window, rather than extrapolating
            # from the few milliseconds between its returned cues.
            if event.stage == "transcribe" and meter.baseline is None:
                meter.baseline = (meter.elapsed(now), meter.percent)
            meter.known = True
            if event.percent is not None:
                percent = max(1, min(99, event.percent))
                if percent > meter.percent:
                    meter.last_advance = meter.elapsed(now)
                meter.percent = max(meter.percent, percent)
                if meter.baseline is None:
                    meter.baseline = (meter.elapsed(now), meter.percent)
            else:
                meter.percent = max(1, meter.percent)
            if event.message == "checkpoint.asr_resume":
                meter.baseline = (meter.elapsed(now), meter.percent)
                meter.last_advance = None
        else:
            meter.freeze(now)
            if event.state == "done":
                meter.percent = 100
                meter.known = True
            elif event.state == "skipped":
                meter.percent = 0

    def stop(self, state: str) -> None:
        for step, meter in self.steps.items():
            if meter.state == "running":
                self.observe(Progress(step, state))

    def restore(self, timings: dict, states: dict) -> None:
        """Old manifests may have no duration for source/options/completion."""
        for step, state in states.items():
            if step not in self.steps:
                continue
            meter = self.steps[step]
            meter.freeze(self.clock())
            meter.state = state
            meter.percent = 100 if state == "done" else 0
            value = timings.get(step)
            if isinstance(value, (int, float)) and math.isfinite(value) and value >= 0:
                meter.seconds = float(value)
                meter.known = True

    def snapshot(self) -> dict:
        now = self.clock()
        return {
            step: {
                "state": meter.state,
                "percent": meter.percent,
                "seconds": meter.elapsed(now),
                "known": meter.known,
            }
            for step, meter in self.steps.items()
        }

    def restore_snapshot(self, data: dict) -> None:
        if not isinstance(data, dict):
            return
        for step, value in data.items():
            if step not in self.steps or not isinstance(value, dict):
                continue
            meter = self.steps[step]
            seconds, percent = value.get("seconds"), value.get("percent")
            if type(seconds) in {int, float} and math.isfinite(seconds) and seconds >= 0:
                meter.seconds = float(seconds)
                meter.known = value.get("known") is True
            if type(percent) is int and 0 <= percent <= 100:
                meter.percent = percent
            state = value.get("state")
            if state in {"waiting", "running", "done", "skipped", "error", "cancelled"}:
                meter.state = "cancelled" if state == "running" else state
            meter.started = None
            meter.waiting = False
            meter.baseline = None
            meter.last_advance = None


def format_duration(seconds: float) -> str:
    minutes, seconds = divmod(max(0, int(seconds)), 60)
    hours, minutes = divmod(minutes, 60)
    return f"{hours:02d}:{minutes:02d}:{seconds:02d}" if hours else f"{minutes:02d}:{seconds:02d}"
