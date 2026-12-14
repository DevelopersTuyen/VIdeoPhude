"""DPAPI credentials/upload sessions, atomic local queue, immutable media snapshots."""

import hashlib
import json
import re
import time
from dataclasses import asdict
from pathlib import Path
from threading import RLock
from uuid import uuid4

from video_ai_studio.domain.social import SocialAccount, SocialPost
from video_ai_studio.domain.social_flow import FlowTracker
from video_ai_studio.domain.workflow import Progress, WorkflowError, check_cancel
from video_ai_studio.licensing.storage import LicenseStore
from video_ai_studio.storage.jobs import write_json


class SocialStore:
    def __init__(self, root, secrets=None, sessions=None, clock=time.time):
        self.root = Path(root)
        self.clock = clock
        self.lock = RLock()
        self.secrets = secrets or LicenseStore("social-accounts", self.root / ".private/social.bin")
        self.sessions = sessions or LicenseStore(
            "social-sessions", self.root / ".private/social-sessions.bin"
        )
        self.path = self.root / "cache/social/state.json"
        self.accounts = {}
        self.posts = {}
        self.load_error = None
        try:
            rows = self.secrets.read().get("accounts", {})
            if not isinstance(rows, dict) or len(rows) > 25:
                raise ValueError()
            for key, row in rows.items():
                account = SocialAccount(**row["account"])
                account.validate()
                if key != account.id or not isinstance(row["credentials"], dict):
                    raise ValueError()
            self.accounts = rows
            if self.path.exists():
                if self.path.stat().st_size > 8_000_000:
                    raise ValueError()
                data = json.loads(self.path.read_text(encoding="utf8"))
                if data.get("version") != 1 or len(data["posts"]) > 500:
                    raise ValueError()
                for row in data["posts"]:
                    post = SocialPost(**row)
                    post.validate()
                    if post.id in self.posts:
                        raise ValueError()
                    if post.state == "committing":
                        post.state, post.error = "uncertain", "social.uncertain_hint"
                    elif post.state == "uploading":
                        post.state, post.error = "paused", "social.interrupted"
                    elif post.state == "queued" and post.due <= self.clock():
                        post.state, post.error = "paused", "social.overdue"
                    if post.state not in {"uploading", "committing"}:
                        post.flow_steps = FlowTracker(
                            post.flow_steps, lambda: post.flow_updated
                        ).stop(post.state)
                    self.posts[post.id] = post
        except (OSError, ValueError, TypeError, KeyError, WorkflowError):
            self.load_error = WorkflowError("social.storage_error")

    def require_ready(self):
        if self.load_error:
            raise self.load_error

    def list_accounts(self):
        with self.lock:
            return [SocialAccount(**r["account"]) for r in self.accounts.values()]

    def add_accounts(self, rows, *, allow_update=True):
        with self.lock:
            self.require_ready()
            updated = dict(self.accounts)
            for account, credentials in rows:
                account.validate()
                old = next(
                    (
                        key
                        for key, row in updated.items()
                        if row["account"]["platform"] == account.platform
                        and row["account"]["target"] == account.target
                    ),
                    None,
                )
                if old:
                    if not allow_update:
                        raise WorkflowError(
                            "openclaw.destination_exists", name=updated[old]["account"]["name"]
                        )
                    account = SocialAccount(old, account.platform, account.target, account.name)
                else:
                    previous = next(
                        (
                            p.account
                            for p in self.posts.values()
                            if p.platform == account.platform and p.target == account.target
                        ),
                        None,
                    )
                    if previous:
                        account = SocialAccount(
                            previous, account.platform, account.target, account.name
                        )
                occupied = updated.get(account.id)
                if occupied and (
                    occupied["account"]["platform"] != account.platform
                    or occupied["account"]["target"] != account.target
                ):
                    raise WorkflowError("social.storage_error")
                updated[account.id] = {"account": asdict(account), "credentials": credentials}
            if len(updated) > 25:
                raise WorkflowError("social.account_limit")
            if len(json.dumps({"accounts": updated}, ensure_ascii=False).encode("utf8")) > 60000:
                raise WorkflowError("social.account_limit")
            self.secrets.write({"accounts": updated})
            self.accounts = updated

    def account(self, identifier):
        with self.lock:
            self.require_ready()
            row = self.accounts.get(identifier)
            if not row:
                raise WorkflowError("social.reconnect")
            return SocialAccount(**row["account"]), dict(row["credentials"])

    def credentials(self, identifier, values):
        with self.lock:
            account, _ = self.account(identifier)
            self.add_accounts([(account, values)])

    def disconnect(self, identifier):
        with self.lock:
            self.require_ready()
            updated = {k: v for k, v in self.accounts.items() if k != identifier}
            self.secrets.write({"accounts": updated})
            self.accounts = updated
            for post in self.posts.values():
                if post.account == identifier and post.state in {"queued", "processing"}:
                    post.state, post.error = "paused", "social.reconnect"
            self.flush()

    def session(self, identifier, value=None):
        with self.lock:
            self.require_ready()
            data = self.sessions.read()
            if value is None:
                return dict(data.get(identifier, {}))
            data[identifier] = value
            if len(json.dumps(data).encode("utf8")) > 60000:
                raise WorkflowError("social.storage_error")
            self.sessions.write(data)

    def clear_session(self, identifier):
        with self.lock:
            data = self.sessions.read()
            data.pop(identifier, None)
            self.sessions.write(data)

    def flush(self):
        with self.lock:
            self.require_ready()
            self.path.parent.mkdir(parents=True, exist_ok=True)
            write_json(
                self.path, {"version": 1, "posts": [p.to_dict() for p in self.posts.values()]}
            )

    def update(self, identifier, **changes):
        with self.lock:
            if "error" in changes and "error_params" not in changes:
                changes["error_params"] = {}
            post = self.posts[identifier]
            before = post.to_dict()
            try:
                for key, value in changes.items():
                    if key not in {
                        "state",
                        "percent",
                        "remote_id",
                        "url",
                        "error",
                        "error_params",
                        "next_check",
                        "due",
                        "original_due",
                        "flow_steps",
                        "flow_updated",
                    }:
                        raise ValueError(key)
                    setattr(post, key, value)
                post.validate()
                self.flush()
            except BaseException:
                self.posts[identifier] = SocialPost(**before)
                raise
            return post

    def media(self, identifier):
        if not re.fullmatch(r"[a-f0-9]{32}", identifier):
            raise WorkflowError("social.invalid")
        return self.root / "cache/social/media" / f"{identifier}.mp4"

    def replay(self, request_id, account_ids, fields):
        """Recover a committed local intent after a bot/process interruption."""
        self.require_ready()
        if not re.fullmatch(r"[a-f0-9]{32}", request_id):
            raise WorkflowError("social.invalid")
        previous = {p.account: p for p in self.posts.values() if p.request_id == request_id}
        if not previous:
            return []
        if len(account_ids) != len(set(account_ids)) or set(previous) != set(account_ids):
            raise WorkflowError("social.request_conflict")
        for identifier in account_ids:
            post = previous[identifier]
            for key in ("title", "description", "privacy", "made_for_kids", "synthetic", "due"):
                expected = (
                    "public"
                    if key == "privacy" and post.platform == "facebook_page"
                    else fields[key]
                )
                actual = (
                    post.original_due
                    if key == "due" and post.original_due is not None
                    else getattr(post, key)
                )
                if actual != expected:
                    raise WorkflowError("social.request_conflict")
        return [previous[a].id for a in account_ids]

    def enqueue(self, source, account_ids, fields, report, cancel, *, request_id=""):
        self.require_ready()
        if request_id:
            with self.lock:
                previous = self.replay(request_id, account_ids, fields)
                if previous:
                    return previous
        # Copy before accepting: later exports must never change a scheduled upload.
        identifier = uuid4().hex
        destination = self.media(identifier)
        destination.parent.mkdir(parents=True, exist_ok=True)
        temporary = destination.with_suffix(".partial")
        source = Path(source)
        total = source.stat().st_size
        digest = hashlib.sha256()
        copied = 0
        try:
            with source.open("rb") as reader, temporary.open("xb") as writer:
                while chunk := reader.read(1024 * 1024):
                    check_cancel(cancel)
                    writer.write(chunk)
                    digest.update(chunk)
                    copied += len(chunk)
                    report(
                        Progress(
                            "social",
                            percent=min(99, copied * 100 // max(total, 1)),
                            message="social.copying",
                        )
                    )
            check_cancel(cancel)
            if copied != total or not copied:
                raise WorkflowError("social.media_changed")
            temporary.replace(destination)
            with self.lock:
                if request_id:
                    previous = self.replay(request_id, account_ids, fields)
                    if previous:
                        destination.unlink(missing_ok=True)
                        return previous
                if (
                    not account_ids
                    or len(account_ids) != len(set(account_ids))
                    or len(self.posts) + len(account_ids) > 500
                ):
                    raise WorkflowError("social.invalid")
                pending = []
                for index, account_id in enumerate(account_ids):
                    account, _ = self.account(account_id)
                    post_id = identifier if index == 0 else uuid4().hex
                    post = SocialPost(
                        post_id,
                        account.id,
                        account.platform,
                        account.target,
                        account.name,
                        fields["title"],
                        fields["description"],
                        "public" if account.platform == "facebook_page" else fields["privacy"],
                        fields["made_for_kids"],
                        fields["synthetic"],
                        fields["due"],
                        self.clock(),
                        digest.hexdigest(),
                        copied,
                        request_id=request_id,
                        batch_id=identifier,
                        batch_index=index + 1,
                    )
                    post.validate()
                    if any(
                        p.account == account.id
                        and p.sha256 == post.sha256
                        and p.state != "cancelled"
                        for p in self.posts.values()
                    ):
                        raise WorkflowError("social.duplicate")
                    pending.append(post)
                # Each request owns a hard link when possible; no mutable source paths in the queue.
                linked = []
                try:
                    for post in pending[1:]:
                        import os

                        snapshot = self.media(post.id)
                        try:
                            os.link(destination, snapshot)
                        except FileExistsError:
                            raise
                        except OSError:
                            # Portable folders on exFAT/network drives may not support links.
                            with destination.open("rb") as reader, snapshot.open("xb") as writer:
                                linked.append(snapshot)
                                while chunk := reader.read(1024 * 1024):
                                    check_cancel(cancel)
                                    writer.write(chunk)
                        else:
                            linked.append(snapshot)
                    check_cancel(cancel)
                except BaseException:
                    for path in linked:
                        path.unlink(missing_ok=True)
                    raise
                for post in pending:
                    self.posts[post.id] = post
                try:
                    self.flush()
                except BaseException:
                    for post in pending:
                        self.posts.pop(post.id, None)
                        self.media(post.id).unlink(missing_ok=True)
                    raise
                return [p.id for p in pending]
        except BaseException:
            temporary.unlink(missing_ok=True)
            if identifier not in self.posts:
                destination.unlink(missing_ok=True)
            raise
