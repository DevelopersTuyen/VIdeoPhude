"""Publishing milestones, independent of Qt, providers and byte-upload estimates."""

from copy import deepcopy

FLOW_STEPS = ("prepare", "browser", "account", "media", "upload", "content", "submit", "verify")
FLOW_STATES = {
    "pending",
    "waiting",
    "waiting_result",
    "running",
    "done",
    "confirmed",
    "paused",
    "error",
    "uncertain",
}
ACTIVE_FLOW_STATES = {"waiting", "running"}
FLOW_MESSAGES = {
    "openclaw.checking_runtime": "prepare",
    "openclaw.cleaning_tabs": "browser",
    "openclaw.opening_page": "browser",
    "openclaw.facebook_checking": "account",
    "openclaw.model_wait": "account",
    "social.flow.prepare_media": "media",
}


def active_flow(steps):
    return next(
        (key for key in FLOW_STEPS if steps.get(key, {}).get("state") in ACTIVE_FLOW_STATES), None
    )


def displayed_flow(steps):
    return active_flow(steps) or next(
        (
            key
            for key in reversed(FLOW_STEPS)
            if steps.get(key, {}).get("state") in {"paused", "error", "uncertain", "waiting_result"}
        ),
        None,
    )


def error_flow(error):
    return (
        "browser"
        if error
        in {
            "openclaw.tabs_check_failed",
            "openclaw.tabs_protected",
            "openclaw.tabs_changed",
            "openclaw.browser_error",
            "openclaw.navigation_failed",
        }
        else None
    )


def flow_elapsed(row, now):
    return row.get("elapsed", 0) + (
        max(0, now - row.get("started", now)) if row.get("state") in ACTIVE_FLOW_STATES else 0
    )


class FlowTracker:
    def __init__(self, steps, clock):
        self.steps, self.clock = deepcopy(steps), clock
        self.detail = None

    def observe(self, event):
        explicit = event.stage.startswith("social_flow.")
        key = (
            event.stage.removeprefix("social_flow.")
            if explicit
            else FLOW_MESSAGES.get(event.message)
        )
        if key not in FLOW_STEPS:
            return False
        self.detail = key
        now = self.clock()
        current = active_flow(self.steps)
        if not explicit and any(
            FLOW_STEPS.index(k) > FLOW_STEPS.index(key) and v["state"] != "pending"
            for k, v in self.steps.items()
        ):
            return False  # A second preflight must not reset milestones already reached.
        if current and current != key:
            previous = self.steps[current]
            previous.update(
                elapsed=flow_elapsed(previous, now),
                started=0,
                state="done"
                if previous["state"] == "running"
                and not previous["warnings"]
                and FLOW_STEPS.index(key) > FLOW_STEPS.index(current)
                else "pending",
            )
        row = self.steps.setdefault(
            key, {"state": "pending", "started": 0, "elapsed": 0, "warnings": 0}
        )
        if event.state == "warning":
            row["warnings"] = min(1000, row["warnings"] + 1)
            if row["state"] not in ACTIVE_FLOW_STATES:
                row.update(state="running", started=now)
            return True
        if row["state"] not in ACTIVE_FLOW_STATES:
            row.update(started=now)
        if event.state == "done":
            row.update(elapsed=flow_elapsed(row, now), started=0, state="done")
            return True
        row["state"] = "waiting" if event.state == "waiting" else "running"
        return True

    def stop(self, state):
        now = self.clock()
        current = active_flow(self.steps) or self.detail
        if state == "completed":
            for key in FLOW_STEPS:
                row = self.steps.setdefault(
                    key, {"state": "pending", "started": 0, "elapsed": 0, "warnings": 0}
                )
                prior = row["state"]
                row.update(
                    elapsed=flow_elapsed(row, now) if prior in {"running", "done"} else 0,
                    started=0,
                    state="done" if prior in {"running", "done"} else "confirmed",
                )
        elif current:
            row = self.steps[current]
            row.update(
                elapsed=flow_elapsed(row, now),
                started=0,
                state="uncertain"
                if state == "uncertain"
                else "error"
                if state == "failed"
                else "waiting_result"
                if state == "processing"
                else "paused",
            )
        return self.steps
