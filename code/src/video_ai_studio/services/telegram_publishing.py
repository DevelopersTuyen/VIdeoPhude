"""Owner-only Telegram menus for the existing local social publishing queue."""

import json
import math
import re
import secrets
from collections import deque
from copy import deepcopy
from datetime import datetime
from pathlib import Path
from time import time
from uuid import uuid4

from video_ai_studio.domain.workflow import WorkflowError, check_cancel
from video_ai_studio.storage.completed_videos import completed_videos
from video_ai_studio.storage.config import load_settings
from video_ai_studio.storage.jobs import write_json


class TelegramPublishing:
    def __init__(self, store, api, social, text, *, clock=time, catalog=None):
        self.store, self.api, self.social, self.text = store, api, social, text
        self.clock = clock
        self.catalog = catalog or (
            lambda cancel: completed_videos(load_settings(store.root).output_dir, cancel)
        )
        self.rows = {}
        self.outbox = deque(maxlen=30)
        self.loaded = None
        self.load_error = False

    @property
    def identity(self):
        s = self.store.settings
        return s.bot_id, s.owner_id

    @property
    def path(self):
        return self.store.path.with_name("publishing.json")

    def _load(self):
        if self.loaded == self.identity:
            return
        self.loaded, self.rows, self.load_error = self.identity, {}, False
        self.outbox.clear()
        try:
            if self.path.exists():
                if self.path.stat().st_size > 32_000_000:
                    raise ValueError()
                payload = json.loads(self.path.read_text(encoding="utf8"))
                if (
                    payload.get("version") != 1
                    or not isinstance(payload.get("drafts"), list)
                    or len(payload["drafts"]) > 100
                ):
                    raise ValueError()
                for row in payload["drafts"]:
                    if not isinstance(row, dict):
                        raise ValueError()
                    if (row.get("bot"), row.get("owner")) != self.identity:
                        continue
                    if not re.fullmatch(r"[A-Za-z0-9_-]{16}", row["id"]) or not re.fullmatch(
                        r"[a-f0-9]{32}", row["request_id"]
                    ):
                        raise ValueError()
                    if row["phase"] not in {
                        "video",
                        "targets",
                        "review",
                        "submitting",
                        "queued",
                        "cancelled",
                        "failed",
                        "paused",
                    }:
                        raise ValueError()
                    if (
                        not isinstance(row["videos"], list)
                        or not isinstance(row["accounts"], list)
                        or not isinstance(row.get("posts", []), list)
                        or not isinstance(row.get("notified"), dict)
                        or not row["videos"]
                        or len(row["videos"]) > 100
                        or len(row["accounts"]) > 25
                        or len(row.get("posts", [])) > 25
                    ):
                        raise ValueError()
                    if any(
                        not isinstance(v, dict)
                        or not isinstance(v.get("title"), str)
                        or len(v["title"]) > 4096
                        or not isinstance(v.get("video"), str)
                        or len(v["video"]) > 4096
                        or not Path(v["video"]).is_absolute()
                        for v in row["videos"]
                    ):
                        raise ValueError()
                    if any(
                        not isinstance(v, str) or not re.fullmatch(r"[a-f0-9]{32}", v)
                        for v in [*row["accounts"], *row.get("posts", [])]
                    ) or len(set(row["accounts"])) != len(row["accounts"]):
                        raise ValueError()
                    if row["selected"] is not None and (
                        type(row["selected"]) is not int
                        or not 0 <= row["selected"] < len(row["videos"])
                    ):
                        raise ValueError()
                    if (
                        row["privacy"] not in {"public", "private", "unlisted"}
                        or row["kids"] is not None
                        and type(row["kids"]) is not bool
                        or type(row["synthetic"]) is not bool
                        or row["delay"] not in {0, 1800, 3600, 86400}
                    ):
                        raise ValueError()
                    if any(
                        type(row[k]) not in (int, float) or not math.isfinite(row[k]) or row[k] < 0
                        for k in ("created", "due")
                    ):
                        raise ValueError()
                    if any(
                        not isinstance(row[k], str) or len(row[k]) > limit
                        for k, limit in (("title", 100), ("description", 5000))
                    ):
                        raise ValueError()
                    if row["phase"] == "submitting":
                        # A restart never silently starts an overdue, uncommitted command.
                        row["phase"] = "paused"
                    row.setdefault("revision", 0)
                    if type(row["revision"]) is not int or not 0 <= row["revision"] <= 999999:
                        raise ValueError()
                    self.rows[row["id"]] = row
        except (OSError, ValueError, TypeError, KeyError):
            self.rows, self.load_error = {}, True

    def _save(self):
        if self.load_error:
            raise WorkflowError("tgpub.storage_error")
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            write_json(self.path, {"version": 1, "drafts": list(self.rows.values())[-100:]})
        except OSError:
            raise WorkflowError("tgpub.storage_error") from None

    def _owned(self, row):
        return self.identity[1] > 0 and (row["bot"], row["owner"]) == self.identity

    def _message(self, text, keyboard=None):
        chunks, current, units = [], [], 0
        for char in text:
            width = 2 if ord(char) > 0xFFFF else 1
            if units + width > 3800:
                chunks.append("".join(current))
                current, units = [], 0
            current.append(char)
            units += width
        chunks.append("".join(current))
        for index, part in enumerate(chunks):
            self.outbox.append(
                (
                    self.identity,
                    {
                        "text": part,
                        "reply_markup": {
                            "inline_keyboard": keyboard or [] if index == len(chunks) - 1 else []
                        },
                    },
                )
            )

    def _button(self, row, action, text):
        return {"text": text[:60], "callback_data": f"votp:{row['id']}:{row['revision']}:{action}"}

    def begin(self, cancel, request=None):
        self._load()
        if self.load_error:
            raise WorkflowError("tgpub.storage_error")
        for previous in self.rows.values():
            if (
                previous["phase"] in {"video", "targets", "review", "paused"}
                and self.clock() - previous["created"] > 86400
            ):
                previous["phase"] = "cancelled"
        if len(self.rows) >= 100:
            removable = next(
                (r["id"] for r in self.rows.values() if r["phase"] in {"cancelled", "failed"}), None
            )
            if removable is None:
                for previous in self.rows.values():
                    if previous["phase"] != "queued":
                        continue
                    posts = self._posts(previous)
                    if posts and all(
                        p["state"] in {"completed", "cancelled"}
                        and previous["notified"].get(p["id"])
                        == [p[k] for k in ("state", "percent", "url", "error")]
                        for p in posts
                    ):
                        # Keep active/uncertain jobs and undelivered results. Only
                        # retire this bot menu; publication history/media stay intact.
                        removable = previous["id"]
                        break
            if removable:
                self.rows.pop(removable)
            else:
                raise WorkflowError("tgpub.too_many")
        if (
            sum(
                r["phase"] in {"video", "targets", "review", "submitting", "paused"}
                for r in self.rows.values()
            )
            >= 10
        ):
            raise WorkflowError("tgpub.too_many")
        if request is not None:
            if request.phase != "completed" or (request.bot_id, request.owner_id) != self.identity:
                raise WorkflowError("telegram.request_missing")
            directory, artifact = (
                Path(request.directory).resolve(),
                Path(request.artifact).resolve(),
            )
            if (
                directory.name != request.job_id
                or not artifact.is_relative_to(directory)
                or not artifact.is_file()
            ):
                raise WorkflowError("telegram.result_missing")
            videos = [
                {
                    "title": request.post_title or request.title or artifact.stem,
                    "video": str(artifact),
                }
            ]
        else:
            videos = [
                {"title": v["title"], "video": str(v["video"])} for v in self.catalog(cancel)[:100]
            ]
        if not videos:
            raise WorkflowError("tgpub.no_videos")
        bot, owner = self.identity
        row = {
            "id": secrets.token_urlsafe(12),
            "request_id": uuid4().hex,
            "bot": bot,
            "owner": owner,
            "revision": 0,
            "created": self.clock(),
            "phase": "video",
            "videos": videos,
            "selected": None,
            "accounts": [],
            "title": "",
            "description": "",
            "privacy": "public",
            "kids": None,
            "synthetic": False,
            "delay": 0,
            "due": 0,
            "posts": [],
            "notified": {},
        }
        if request is not None:
            row.update(
                selected=0,
                phase="targets",
                title=videos[0]["title"][:100],
                description="\n\n".join(
                    s for s in (request.post_title or request.title, request.post_hashtags) if s
                )[:5000],
            )
        self.rows[row["id"]] = row
        self._save()
        self.render(row)
        return row["id"]

    def handle_update(self, update, cancel):
        """Validate owner again here: this component also has a standalone test boundary."""
        self._load()
        query = update.get("callback_query")
        message = query.get("message", {}) if isinstance(query, dict) else update.get("message", {})
        if not isinstance(message, dict):
            return False
        sender = query.get("from", {}) if isinstance(query, dict) else message.get("from", {})
        chat = message.get("chat", {})
        if not isinstance(sender, dict) or not isinstance(chat, dict):
            return False
        if (
            self.identity[1] <= 0
            or sender.get("is_bot")
            or sender.get("id") != self.identity[1]
            or chat.get("id") != self.identity[1]
            or chat.get("type") != "private"
        ):
            return False
        if isinstance(query, dict):
            data = query.get("data", "")
            if not isinstance(data, str) or not data.startswith("votp:"):
                return False
            match = re.fullmatch(
                r"votp:([A-Za-z0-9_-]{16}):([0-9]{1,6}):([a-z][a-z0-9_]{0,40})", data
            )
            if not match:
                raise WorkflowError("telegram.invalid_callback")
            row = self.rows.get(match[1])
            if row is None or not self._owned(row):
                raise WorkflowError("telegram.request_missing")
            if int(match[2]) != row["revision"]:
                raise WorkflowError("tgpub.stale")
            self._action(row, match[3])
            return True
        text = message.get("text", "")
        if not isinstance(text, str):
            return False
        if not text.strip():
            return False
        command, *arguments = text.strip().split(maxsplit=2)
        command = command.split("@")[0]
        if command == "/publish":
            request = None
            if arguments:
                existing = self.rows.get(arguments[0])
                if existing and self._owned(existing):
                    self.render(existing)
                    return True
                request = self.store.requests.get(arguments[0])
                if request is None:
                    raise WorkflowError("telegram.request_missing")
            self.begin(cancel, request)
        elif command == "/posts":
            rows = [r for r in self.rows.values() if self._owned(r) and r["posts"]][-5:]
            if not rows:
                self._message(self.text("tgpub.no_posts"))
            for row in self.rows.values():
                if self._owned(row) and row["phase"] == "paused":
                    self.render(row)
            for row in rows:
                for post in self._posts(row):
                    self._message(self._post_text(post))
        elif command in {"/publish_title", "/publish_caption"}:
            if len(arguments) != 2:
                raise WorkflowError("tgpub.edit_usage")
            row = self.rows.get(arguments[0])
            if not row or not self._owned(row) or row["phase"] != "targets":
                raise WorkflowError("telegram.request_missing")
            key, limit = ("title", 100) if command == "/publish_title" else ("description", 5000)
            if len(arguments[1]) > limit or (key == "title" and not arguments[1].strip()):
                raise WorkflowError("social.fields_required")
            row[key] = arguments[1].strip()
            row["revision"] += 1
            self._save()
            self.render(row)
        else:
            return False
        return True

    def _action(self, row, action):
        before = deepcopy(row)
        if (
            self.clock() - row["created"] > 86400
            and row["phase"] not in {"queued", "submitting"}
            and action != "cancel"
        ):
            raise WorkflowError("telegram.request_expired")
        if action == "cancel" and row["phase"] in {
            "video",
            "targets",
            "review",
            "paused",
            "failed",
        }:
            row["phase"] = "cancelled"
        elif row["phase"] == "video":
            if re.fullmatch(r"page_[0-9]{1,2}", action):
                self.render(row, int(action[5:]))
                return
            if not re.fullmatch(r"v[0-9]{1,2}", action) or int(action[1:]) >= len(row["videos"]):
                raise WorkflowError("telegram.invalid_callback")
            chosen = row["videos"][int(action[1:])]
            row.update(selected=0, videos=[chosen], phase="targets")
            row["title"] = chosen["title"][:100]
            row["description"] = row["title"]
        elif action == "back" and row["phase"] == "review":
            row["phase"] = "targets"
        elif action == "confirm" and row["phase"] == "review":
            self._fields(row)
            row["phase"] = "submitting"
        elif action == "resume_intent" and row["phase"] == "paused":
            self._fields(row)
            row["phase"] = "submitting"
        elif row["phase"] == "targets":
            if action.startswith("t") and re.fullmatch(r"t[a-f0-9]{32}", action):
                account, credentials = self.social.store.account(action[1:])
                if credentials.get("backend") != "openclaw":
                    raise WorkflowError("social.reconnect")
                if account.id in row["accounts"]:
                    row["accounts"].remove(account.id)
                else:
                    row["accounts"].append(account.id)
            elif action == "privacy":
                choices = ("public", "unlisted", "private")
                row["privacy"] = choices[(choices.index(row["privacy"]) + 1) % 3]
            elif action == "kids":
                row["kids"] = False if row["kids"] is None else not row["kids"]
            elif action == "ai":
                row["synthetic"] = not row["synthetic"]
            elif action == "when":
                choices = (0, 1800, 3600, 86400)
                row["delay"] = choices[(choices.index(row["delay"]) + 1) % 4]
                row["due"] = self.clock() + row["delay"] if row["delay"] else 0
            elif action == "review":
                self._fields(row)
                row["phase"] = "review"
            else:
                raise WorkflowError("telegram.invalid_callback")
        elif row["phase"] == "queued" and action == "confirm":
            self._message(self.text("tgpub.already_queued"))
            return
        else:
            raise WorkflowError("telegram.already_started")
        row["revision"] += 1
        try:
            self._save()  # Confirmation intent is durable before queue copy/network work.
        except WorkflowError:
            row.clear()
            row.update(before)
            raise
        self.render(row)

    def _fields(self, row):
        if not row["accounts"] or row["selected"] is None or not row["title"].strip():
            raise WorkflowError("social.fields_required")
        accounts = [self.social.store.account(a) for a in row["accounts"]]
        if any(c.get("backend") != "openclaw" for _, c in accounts):
            raise WorkflowError("social.reconnect")
        platforms = [a.platform for a, _ in accounts]
        if "youtube" in platforms and row["kids"] is None:
            raise WorkflowError("social.fields_required")
        if "tiktok" in platforms and row["privacy"] == "unlisted":
            raise WorkflowError("social.tiktok_privacy")
        # Freeze 'now' once; repeated confirmation/recovery must preserve the intent.
        if not row["due"]:
            row["due"] = self.clock()
        if row["delay"] and row["due"] <= self.clock() and row["phase"] in {"targets", "review"}:
            raise WorkflowError("social.fields_required")
        return {
            "title": row["title"],
            "description": row["description"],
            "privacy": row["privacy"],
            "made_for_kids": bool(row["kids"]),
            "synthetic": row["synthetic"],
            "due": row["due"],
        }

    def render(self, row, offset=0):
        t = self.text
        buttons = []
        lines = [t("tgpub.heading", id=row["id"])]
        if row["phase"] == "video":
            lines.append(t("tgpub.choose_video"))
            if offset < 0 or offset >= len(row["videos"]):
                raise WorkflowError("telegram.invalid_callback")
            for i in range(offset, min(offset + 8, len(row["videos"]))):
                buttons.append([self._button(row, f"v{i}", row["videos"][i]["title"])])
            if offset + 8 < len(row["videos"]):
                buttons.append([self._button(row, f"page_{offset + 8}", t("tgpub.next"))])
            buttons.append([self._button(row, "cancel", t("close.cancel"))])
        elif row["phase"] in {"targets", "review"}:
            lines += [row["title"], row["description"], t("tgpub.consent")]
            accounts = [
                (a, c)
                for a in self.social.store.list_accounts()
                for _, c in [self.social.store.account(a.id)]
                if c.get("backend") == "openclaw"
            ]
            for account, credentials in accounts:
                if row["phase"] == "targets":
                    identifier = credentials.get("target_url", "").removeprefix("https://www.")[
                        -25:
                    ]
                    buttons.append(
                        [
                            self._button(
                                row,
                                "t" + account.id,
                                ("✓ " if account.id in row["accounts"] else "□ ")
                                + account.name[:24]
                                + " · "
                                + identifier,
                            )
                        ]
                    )
                elif account.id in row["accounts"]:
                    lines.append(
                        t("social.platform." + account.platform)
                        + " · "
                        + account.name
                        + "\n"
                        + credentials.get("target_url", "")
                    )
            lines.append(t("social.privacy." + row["privacy"]))
            lines.append(t("social.children." + str(row["kids"]).lower()))
            lines.append(t("tgpub.ai", value=t("tgpub.yes" if row["synthetic"] else "tgpub.no")))
            lines.append(
                t(
                    "tgpub.when",
                    value=datetime.fromtimestamp(row["due"]).strftime("%d/%m/%Y %H:%M")
                    if row["due"] and row["delay"]
                    else t("tgpub.now"),
                )
            )
            if row["phase"] == "targets":
                lines.append(t("tgpub.edit_help", id=row["id"]))
                if not accounts:
                    lines.append(t("tgpub.no_accounts"))
                buttons += [
                    [
                        self._button(row, "privacy", t("social.privacy")),
                        self._button(row, "kids", t("social.children")),
                    ],
                    [
                        self._button(row, "ai", t("tgpub.ai_button")),
                        self._button(row, "when", t("tgpub.when_button")),
                    ],
                    [
                        self._button(row, "review", t("tgpub.review")),
                        self._button(row, "cancel", t("close.cancel")),
                    ],
                ]
            else:
                buttons += [
                    [self._button(row, "confirm", t("tgpub.confirm"))],
                    [
                        self._button(row, "back", t("tgpub.back")),
                        self._button(row, "cancel", t("close.cancel")),
                    ],
                ]
        elif row["phase"] == "paused":
            lines.append(t("tgpub.paused_intent"))
            buttons.append(
                [
                    self._button(row, "resume_intent", t("tgpub.resume_intent")),
                    self._button(row, "cancel", t("close.cancel")),
                ]
            )
        else:
            lines.append(t("tgpub.phase." + row["phase"]))
        self._message("\n\n".join(lines), buttons)

    def _posts(self, row):
        with self.social.store.lock:
            return [
                self.social.store.posts[p].to_dict()
                for p in row["posts"]
                if p in self.social.store.posts
            ]

    def _post_text(self, post):
        lines = [
            post["account_name"],
            post["title"],
            self.text("social.state." + post["state"]) + f" · {post['percent']}%",
            self.text(
                "tgpub.when", value=datetime.fromtimestamp(post["due"]).strftime("%d/%m/%Y %H:%M")
            ),
        ]
        if post["url"]:
            lines.append(post["url"])
        if post["error"]:
            try:
                lines.append(self.text(post["error"], **post.get("error_params", {})))
            except KeyError:
                lines.append(self.text("social.service_error"))
        if post["state"] in {"uncertain", "failed", "paused"}:
            lines.append(self.text("tgpub.check_desktop"))
        return "\n".join(lines)[:3900]

    def tick(self, cancel):
        self._load()
        check_cancel(cancel)
        if self.load_error or not self.identity[1]:
            return
        waiting = next(
            (r for r in self.rows.values() if self._owned(r) and r["phase"] == "submitting"), None
        )
        if waiting:
            try:
                fields = self._fields(waiting)
                video = Path(waiting["videos"][waiting["selected"]]["video"])
                waiting["posts"] = self.social.enqueue(
                    video,
                    waiting["accounts"],
                    fields,
                    lambda _: None,
                    cancel,
                    consent=True,
                    request_id=waiting["request_id"],
                )
                waiting["phase"] = "queued"
            except WorkflowError as error:
                waiting["phase"] = "failed"
                self._message(self.text(error.key, **error.params))
            except OSError:
                waiting["phase"] = "failed"
                self._message(self.text("tgpub.storage_error"))
            self._save()
            self.render(waiting)
        if self.outbox:
            identity, payload = self.outbox[0]
            if identity == self.identity:
                self.api.call("sendMessage", dict(payload, chat_id=identity[1]), cancel=cancel)
            self.outbox.popleft()
            return
        # One durable status notification per polling cycle, including each destination's link.
        for row in self.rows.values():
            if not self._owned(row) or row["phase"] != "queued":
                continue
            for post in self._posts(row):
                signature = [post[k] for k in ("state", "percent", "url", "error")]
                if row["notified"].get(post["id"]) != signature:
                    self.api.call(
                        "sendMessage",
                        {"chat_id": self.identity[1], "text": self._post_text(post)},
                        cancel=cancel,
                    )
                    row["notified"][post["id"]] = signature
                    self._save()
                    return
