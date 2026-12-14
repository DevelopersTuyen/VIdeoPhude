"""Local publishing queue with explicit consent, checkpoints and duplicate protection."""

import hashlib
import math
from copy import deepcopy

from video_ai_studio.domain.social_flow import FlowTracker
from video_ai_studio.domain.workflow import Cancelled, Progress, WorkflowError, check_cancel
from video_ai_studio.providers.contracts import SocialPublisher
from video_ai_studio.services.connectivity import network_policy


def check_social_media(source, platforms, cancel):
    import av

    check_cancel(cancel)
    try:
        with av.open(str(source)) as container:
            if not container.streams.video:
                raise ValueError()
            stream = container.streams.video[0]
            duration = (
                float(container.duration / av.time_base)
                if container.duration
                else float(stream.duration * stream.time_base)
            )
            if "youtube" in platforms and (stream.width > stream.height or not 0 < duration <= 180):
                raise WorkflowError("social.shorts_format")
    except WorkflowError:
        raise
    except Exception:
        raise WorkflowError("social.invalid_video") from None
    check_cancel(cancel)


class SocialEngine:
    def __init__(
        self,
        store,
        publisher: SocialPublisher,
        authorize=lambda: None,
        policy=None,
        changed=lambda: None,
    ):
        self.store = store
        self.publisher = publisher
        self.authorize = authorize
        self.policy = policy or network_policy()
        self.changed = changed

    def enqueue(self, source, accounts, fields, report, cancel, *, consent=False, request_id=""):
        if consent is not True:
            raise WorkflowError("social.consent_required")
        self.authorize()
        self.policy.require_internet()
        platforms = [self.store.account(a)[0].platform for a in accounts]
        if "tiktok" in platforms and fields.get("privacy") == "unlisted":
            raise WorkflowError("social.tiktok_privacy")
        if request_id:
            with self.store.lock:
                previous = self.store.replay(request_id, accounts, fields)
                if previous:
                    return previous
        check_social_media(source, platforms, cancel)
        result = self.store.enqueue(source, accounts, fields, report, cancel, request_id=request_id)
        self.changed()
        return result

    def due(self):
        if self.store.load_error:
            return None
        now = self.store.clock()
        with self.store.lock:
            checking = [p for p in self.store.posts.values() if p.state == "processing"]
            if checking:
                post = min(checking, key=lambda p: (p.next_check, p.created))
                return post.id if post.next_check <= now else None
            rows = [
                p
                for p in self.store.posts.values()
                if (p.state == "queued" and p.due <= now) and self.queue_blocker(p.id) is None
            ]
            return (
                min(
                    rows,
                    key=lambda p: (p.next_check if p.state == "processing" else p.due, p.created),
                ).id
                if rows
                else None
            )

    def queue_blocker(self, identifier):
        with self.store.lock:
            post = self.store.posts.get(identifier)
            if post is None:
                return None
            if post.state == "queued":
                active = next(
                    (
                        p.id
                        for p in self.store.posts.values()
                        if p.id != identifier
                        and p.state in {"uploading", "committing", "processing"}
                    ),
                    None,
                )
                if active:
                    return active
            if not post.batch_id:
                return None
            rows = sorted(
                (p for p in self.store.posts.values() if p.batch_id == post.batch_id),
                key=lambda p: (p.due, p.batch_index, p.created, p.id),
            )
            for previous in rows:
                if previous.id == identifier:
                    break
                # Keep the order, but a finished destination (even failed/uncertain) no longer
                # holds the rest of the batch: those wait for the user in their own row.
                if previous.state in {"queued", "uploading", "committing", "processing"}:
                    return previous.id
            return None

    def update(self, identifier, **changes):
        value = self.store.update(identifier, **changes)
        self.changed()
        return value

    def run(self, identifier, report, cancel, *, verify=False):
        post = self.store.posts[identifier]
        remote = post.remote_id
        flow = FlowTracker(
            post.flow_steps if verify or post.state == "processing" else {}, self.store.clock
        )

        def progress(event):
            changes = {}
            if event.percent is not None:
                changes["percent"] = event.percent
            if flow.observe(event):
                changes.update(flow_steps=deepcopy(flow.steps), flow_updated=self.store.clock())
            if changes:
                self.update(post.id, **changes)
            report(event)

        try:
            self.authorize()
            self.policy.require_internet()
            account, _ = self.store.account(post.account)
            if account.target != post.target or account.platform != post.platform:
                raise WorkflowError("social.reconnect")
            if verify:
                progress(Progress("social_flow.verify", message="social.flow.verify"))
                remote = self.publisher.reconcile(post, self.store.session(post.id), cancel)
                self.update(post.id, remote_id=remote, state="processing", percent=95, error="")
            elif post.state != "processing":
                with self.store.lock:
                    post = self.store.posts[identifier]
                    if post.state != "queued":
                        raise WorkflowError("social.invalid")
                    if post.due > self.store.clock():
                        return post.id
                    self.update(post.id, state="uploading", error="")
                progress(Progress("social_flow.prepare", message="social.flow.prepare"))
                media = self.store.media(post.id)
                digest = hashlib.sha256()
                with media.open("rb") as stream:
                    while chunk := stream.read(1024 * 1024):
                        check_cancel(cancel)
                        digest.update(chunk)
                if media.stat().st_size != post.size or digest.hexdigest() != post.sha256:
                    raise WorkflowError("social.media_changed")

                remote = self.publisher.publish(
                    post,
                    media,
                    self.store.session(post.id),
                    lambda value: self.store.session(post.id, value),
                    lambda: self.update(post.id, state="committing", percent=94),
                    progress,
                    cancel,
                )
                # Save remote ID before cancellation/status checks: publishing may already be complete.
                self.update(post.id, remote_id=remote, state="processing", percent=95)
                progress(
                    Progress("social_flow.submit", state="done", message="social.flow.receipt")
                )
            check_cancel(cancel)
            progress(Progress("social_flow.verify", message="social.flow.verify"))
            done, url = self.publisher.status(post, cancel)
            self.update(
                post.id,
                state="completed" if done else "processing",
                percent=100 if done else 95,
                url=url,
                error="",
                next_check=self.store.clock() + 15,
            )
            if done:
                self.store.clear_session(post.id)
        except (Cancelled, OSError, WorkflowError) as error:
            if not flow.steps:
                flow.observe(Progress("social_flow.prepare"))
            key = (
                error.key
                if isinstance(error, WorkflowError)
                else "social.interrupted"
                if isinstance(error, Cancelled)
                else "social.media_changed"
            )
            known_remote = remote or post.remote_id or self.store.posts[identifier].remote_id
            if not known_remote and (
                post.state == "committing"
                or (verify and not post.remote_id and key != "social.incomplete_upload")
                or self._may_have_published(post)
            ):
                state = "paused" if self._retry_is_safe(post) else "uncertain"
            elif known_remote:
                state = "paused"
            else:
                state = (
                    "paused"
                    if key
                    in {
                        "social.network_error",
                        "social.interrupted",
                        "social.incomplete_upload",
                        "openclaw.login_required",
                        "openclaw.setup_required",
                        "openclaw.missing",
                        "network.offline",
                        "network.checking",
                        "network.license_check",
                    }
                    else "failed"
                )
            self.update(
                post.id,
                state=state,
                error=key,
                remote_id=known_remote,
                error_params=error.params if isinstance(error, WorkflowError) else {},
            )
        except Exception:
            if not flow.steps:
                flow.observe(Progress("social_flow.prepare"))
            known_remote = remote or post.remote_id
            uncertain = not known_remote and (
                post.state == "committing" or verify or self._may_have_published(post)
            )
            self.update(
                post.id,
                state="paused"
                if known_remote or (uncertain and self._retry_is_safe(post))
                else "uncertain"
                if uncertain
                else "failed",
                error="social.service_error",
                remote_id=known_remote,
            )
        finally:
            if flow.steps:
                current = self.store.posts[identifier]
                self.update(
                    identifier,
                    flow_steps=deepcopy(flow.stop(current.state)),
                    flow_updated=self.store.clock(),
                )
        return post.id

    def retry(self, identifier):
        with self.store.lock:
            post = self.store.posts[identifier]
            if post.state not in {
                "paused",
                "failed",
                "uncertain",
            } or self.retry_requires_confirmation(identifier):
                raise WorkflowError("social.uncertain_hint")
            self.store.account(post.account)
            if post.error == "social.session_expired" and not post.remote_id:
                self.store.clear_session(post.id)
            self.update(
                identifier,
                state="processing" if post.remote_id else "queued",
                error="",
                next_check=0,
                percent=95 if post.remote_id else 0,
            )

    def can_reschedule(self, identifier):
        with self.store.lock:
            post = self.store.posts.get(identifier)
            return bool(
                post
                and post.state in {"queued", "paused", "failed"}
                and not post.remote_id
                and not post.url
                and not self._may_have_published(post)
            )

    def reschedule(self, identifier, due):
        """Move an unpublished local job; preserve the original intent for bot replay."""
        with self.store.lock:
            self.store.require_ready()
            if not self.can_reschedule(identifier):
                raise WorkflowError("social.reschedule_blocked")
            if type(due) not in (float, int) or not math.isfinite(due) or due <= self.store.clock():
                raise WorkflowError("social.reschedule_future")
            post = self.store.posts[identifier]
            self.store.account(post.account)
            try:
                return self.update(
                    identifier,
                    due=due,
                    original_due=post.due if post.original_due is None else post.original_due,
                    state="queued",
                    percent=0,
                    error="",
                    next_check=0,
                )
            except OSError:
                raise WorkflowError("social.storage_error") from None

    def _may_have_published(self, post):
        check = getattr(self.publisher, "may_have_published", None)
        return bool(check and check(post, self.store.session(post.id)))

    def _retry_is_safe(self, post):
        check = getattr(self.publisher, "retry_is_safe", None)
        return bool(check and check(post, self.store.session(post.id)))

    def retry_requires_confirmation(self, identifier):
        post = self.store.posts[identifier]
        if post.remote_id:
            return False
        if post.state == "uncertain":
            return not self._retry_is_safe(post)
        return self._may_have_published(post)

    def allow_retry_unpublished(self, identifier, *, confirmed=False):
        """Keep the video/text; enable retry only after a human confirms no post exists."""
        with self.store.lock:
            post = self.store.posts[identifier]
            if (
                confirmed is not True
                or post.state not in {"uncertain", "failed", "paused"}
                or post.remote_id
            ):
                raise WorkflowError("social.uncertain_hint")
            self.store.account(post.account)
            self.store.clear_session(identifier)
            self.update(identifier, state="paused", error="", percent=0, url="", next_check=0)

    def cancel(self, identifier):
        with self.store.lock:
            post = self.store.posts[identifier]
            if post.state in {"queued", "paused", "failed"} and not post.remote_id:
                self.update(identifier, state="cancelled")
            else:
                raise WorkflowError("social.uncertain_hint")

    def resolve_unpublished(self, identifier):
        """Only after the user explicitly checks the platform and confirms no post exists."""
        with self.store.lock:
            post = self.store.posts[identifier]
            if post.state != "uncertain" or post.remote_id:
                raise WorkflowError("social.invalid")
            self.update(identifier, state="cancelled", error="")
            self.store.clear_session(identifier)
