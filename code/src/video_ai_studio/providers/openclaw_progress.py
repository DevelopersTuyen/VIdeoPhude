"""Read-only browser-tool milestones from this isolated OpenClaw execution.

No transcript, caption, token or snapshot text is logged or persisted here.
Unknown/compressed schemas leave progress unknown rather than inventing stages.
"""

import json
import re
import sqlite3
from contextlib import closing
from pathlib import Path
from time import monotonic

from video_ai_studio.domain.workflow import Progress


class AgentProgress:
    def __init__(
        self, state, payload, target_id, report, *, clock=monotonic, phase="upload", allow_edit=True
    ):
        self.state, self.payload, self.target_id, self.report = (
            Path(state).resolve(),
            payload,
            target_id,
            report,
        )
        self.clock, self.last, self.seq, self.db = clock, -1e9, 0, None
        self.calls, self.refs, self.phase = {}, {}, phase
        self.allow_edit = allow_edit

    def poll(self, *, force=False):
        if not force and self.clock() - self.last < 0.5:
            return
        self.last = self.clock()
        try:
            if self.db is None:
                self.db = next(
                    (
                        p.resolve()
                        for p in self.state.rglob("openclaw-agent.sqlite")
                        if p.resolve().is_relative_to(self.state)
                    ),
                    None,
                )
            if self.db is None:
                return
            with closing(
                sqlite3.connect(self.db.as_uri() + "?mode=ro", uri=True, timeout=0.05)
            ) as db:
                rows = db.execute(
                    "SELECT seq, CASE WHEN length(event_json)<=2000000 THEN event_json ELSE NULL END "
                    "FROM transcript_events WHERE seq>? AND message_role IN ('assistant','toolResult') "
                    "ORDER BY seq LIMIT 64",
                    (self.seq,),
                ).fetchall()
        except (OSError, sqlite3.Error):
            return
        for seq, content in rows:
            if type(seq) is not int:
                continue
            self.seq = max(self.seq, seq)
            if not isinstance(content, str):
                continue
            try:
                event = json.loads(content)
            except (ValueError, TypeError):
                continue
            self.observe(event)

    def observe(self, event):
        message = event.get("message", {}) if isinstance(event, dict) else {}
        if not isinstance(message, dict):
            return
        if message.get("role") == "assistant":
            content = message.get("content", [])
            if not isinstance(content, list):
                return
            for item in content:
                if (
                    not isinstance(item, dict)
                    or item.get("type") != "toolCall"
                    or item.get("name") != "browser"
                ):
                    continue
                args = item.get("arguments")
                if (
                    not isinstance(args, dict)
                    or args.get("targetId") not in (None, self.target_id)
                    or args.get("profile") not in (None, "video-ot")
                ):
                    continue
                identifier = item.get("id")
                if not isinstance(identifier, str) or not 1 <= len(identifier) <= 200:
                    continue
                if len(self.calls) >= 128:
                    self.calls.pop(next(iter(self.calls)))
                self.calls[identifier] = args
                step = self._step(args)
                if step:
                    self.phase = step
                    self.report(
                        Progress("social_flow." + step, message="social.flow.agent_" + step)
                    )
        elif message.get("role") == "toolResult" and message.get("toolName") == "browser":
            identifier = message.get("toolCallId")
            if not isinstance(identifier, str):
                return
            args = self.calls.pop(identifier, None)
            if args is None:
                return
            if message.get("isError"):
                action = args.get("action", "browser")
                action = (
                    action
                    if isinstance(action, str) and re.fullmatch(r"[a-z_]{1,32}", action)
                    else "browser"
                )
                self.report(
                    Progress(
                        "social_flow." + self.phase,
                        state="warning",
                        message="social.flow.tool_error",
                        params={"action": action},
                    )
                )
                return
            step = self._step(args)
            if step in {"upload", "content"}:
                self.report(
                    Progress(
                        "social_flow." + step,
                        state="done",
                        message="social.flow." + step + "_accepted",
                    )
                )
            if args.get("action") == "snapshot":
                blocks = message.get("content", [])
                texts = (
                    [b.get("text", "") for b in blocks if isinstance(b, dict)]
                    if isinstance(blocks, list)
                    else []
                )
                details = message.get("details", {})
                if isinstance(details, dict):
                    texts.append(details.get("snapshot", ""))
                for text in texts:
                    if not isinstance(text, str):
                        continue
                    try:
                        data = json.loads(text)
                        if isinstance(data, dict) and isinstance(data.get("snapshot"), str):
                            text = data["snapshot"]
                    except ValueError:
                        pass
                    for label, ref in re.findall(
                        r'button "([^"\n]{1,120})" \[ref=([A-Za-z0-9_-]{1,64})\]', text[:300000]
                    ):
                        if len(self.refs) < 512:
                            self.refs[ref] = label.strip().casefold()

    def _step(self, args):
        if not self.allow_edit:
            return None
        if args.get("action") == "upload":
            paths = args.get("paths")
            expected = str(self.payload.get("video_path", "")).replace("\\", "/").casefold()
            if (
                expected
                and isinstance(paths, list)
                and len(paths) == 1
                and isinstance(paths[0], str)
                and paths[0].replace("\\", "/").casefold() == expected
            ):
                return "upload"
        if args.get("action") == "act" and isinstance(args.get("request"), dict):
            request = args["request"]
            if request.get("kind") in {"type", "fill"}:
                text = request.get("text")
                if (
                    isinstance(text, str)
                    and text.strip()
                    and text in {self.payload.get("title"), self.payload.get("description")}
                ):
                    return "content"
            if (
                request.get("kind") == "click"
                and isinstance(request.get("ref"), str)
                and self.refs.get(request["ref"])
                in {
                    "đăng",
                    "đăng ngay",
                    "post",
                    "publish",
                    "xuất bản",
                    "đăng video",
                }
            ):
                return "submit"
        return None
