"""Polling, authorized remote requests and result delivery; no Qt dependency."""

import secrets
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from pathlib import Path
from queue import Empty, SimpleQueue
from threading import Event
from time import time
from uuid import uuid4

from video_ai_studio.domain.telegram import TelegramRequest, callback, cycle_request, remote_url
from video_ai_studio.domain.workflow import Cancelled, Progress, WorkflowError, check_cancel
from video_ai_studio.media.telegram import prepare_telegram_video
from video_ai_studio.providers.contracts import TelegramClient
from video_ai_studio.services.connectivity import network_policy
from video_ai_studio.services.telegram_post import TelegramPostPreparer, post_fields


class DeliveryCancel:
    def __init__(self, stop, local):
        self.stop, self.local = stop, local

    def is_set(self):
        return self.stop.is_set() or self.local.is_set()


class TelegramEngine:
    def __init__(
        self,
        store,
        api: TelegramClient,
        text,
        defaults,
        submit,
        control,
        *,
        gate=None,
        authorize=None,
        clock=time,
        prepare_video=prepare_telegram_video,
        prepare_post=None,
        publishing=None,
    ):
        self.store, self.api, self.text, self.defaults = store, api, text, defaults
        self.submit, self.control, self.gate = submit, control, gate
        self.authorize = authorize or (lambda: None)
        self.clock, self.prepare_video = clock, prepare_video
        self.prepare_post = prepare_post or TelegramPostPreparer(store.root, gate)
        self.publishing = publishing
        self._cancel = Event()
        self.commands = SimpleQueue()
        self.messages = deque(maxlen=30)
        self.pair_code, self.pair_until = "", 0
        self.delivery_cancel = Event()
        self.delivering = ""
        self._last_menu = 0
        self._menu_times = {}
        self._messages_after = 0
        self._report = lambda _: None

    def notify(self, identifier, **changes):
        self.commands.put(("job", identifier, changes))

    def _owned(self, request):
        settings = self.store.settings
        return (
            request.bot_id == settings.bot_id
            and request.owner_id == settings.owner_id
            and settings.owner_id > 0
        )

    def pair(self):
        self.pair_code, self.pair_until = secrets.token_urlsafe(18), self.clock() + 600
        self._report(
            Progress(
                "telegram",
                message="telegram.pair_ready",
                params={"code": self.pair_code, "username": self.store.settings.username},
            )
        )

    def process_update(self, update):
        """Persist the intent before emitting queue commands; repeated updates cannot enqueue twice."""
        identifier = update.get("update_id")
        if type(identifier) is not int or identifier < self.store.offset:
            return
        message = update.get("message")
        query = update.get("callback_query")
        if isinstance(query, dict):
            message = query.get("message")
            sender = query.get("from", {})
        else:
            sender = message.get("from", {}) if isinstance(message, dict) else {}
        sender = sender if isinstance(sender, dict) else {}
        chat = message.get("chat", {}) if isinstance(message, dict) else {}
        chat = chat if isinstance(chat, dict) else {}
        user = sender.get("id")
        private = (
            chat.get("type") == "private"
            and type(user) is int
            and user > 0
            and chat.get("id") == user
            and not sender.get("is_bot", False)
        )
        try:
            if not private:
                return
            text = message.get("text", "")
            settings = self.store.settings
            if (
                not settings.owner_id
                and not query
                and self.pair_code
                and self.clock() < self.pair_until
                and isinstance(text, str)
                and secrets.compare_digest(
                    text.strip().encode("utf8", errors="replace"),
                    ("/start " + self.pair_code).encode("utf8"),
                )
            ):
                self.store.save_settings(replace(settings, owner_id=user))
                self.pair_code = ""
                self.messages.append(self.text("telegram.paired_message"))
                self._report(
                    Progress("telegram", message="telegram.connected", params={"owner": user})
                )
                return
            if settings.owner_id != user:
                return
            if self.publishing is not None and self.publishing.handle_update(update, self._cancel):
                return
            if query:
                self._callback(query)
                return
            if not isinstance(text, str):
                return
            command = text.strip().split(" ", 1)[0].split("@")[0]
            if command in {"/start", "/help", "/new"}:
                self.messages.append(self.text("telegram.bot_help"))
            elif command == "/status":
                recent = [r for r in self.store.requests.values() if self._owned(r)][-6:]
                if not recent:
                    self.messages.append(self.text("telegram.bot_help"))
                for request in recent:
                    request.dirty = True
            else:
                entities = message.get("entities", [])
                entities = entities if isinstance(entities, list) else []
                extra = [
                    e.get("url", "")
                    for e in entities
                    if isinstance(e, dict) and e.get("type") == "text_link"
                ]
                url = remote_url(text + " " + " ".join(extra))
                active = sum(
                    self._owned(r) and r.phase not in {"completed", "cancelled", "failed"}
                    for r in self.store.requests.values()
                )
                if active >= 16:
                    raise WorkflowError("telegram.queue_full")
                options = self.defaults()
                options.validate()
                request = TelegramRequest(
                    secrets.token_urlsafe(9),
                    settings.bot_id,
                    user,
                    url,
                    options,
                    self.clock(),
                    uuid4().hex,
                )
                self.store.add(request)
        except WorkflowError as error:
            self.messages.append(self.text(error.key, **error.params))
        finally:
            self.store.offset = max(self.store.offset, identifier + 1)
            self.store.flush()

    def _callback(self, query):
        identifier, action = callback(query.get("data", ""))
        request = self.store.requests.get(identifier)
        if request is None or not self._owned(request):
            raise WorkflowError("telegram.request_missing")
        if request.phase == "configure" and self.clock() - request.created_at > 86400:
            request.phase, request.dirty = "cancelled", True
            raise WorkflowError("telegram.request_expired")
        if action == "start":
            if request.phase != "configure":
                raise WorkflowError("telegram.already_started")
            request.options.validate()
            request.phase, request.dirty = "starting", True
            self.store.flush()
            self.submit(request.to_dict())
        elif action == "cancel" and request.phase == "configure":
            request.phase, request.dirty = "cancelled", True
        elif action in {"pause", "resume"}:
            if action == "pause" and request.phase not in {"queued", "running", "starting"}:
                raise WorkflowError("telegram.already_started")
            if action == "resume" and request.phase not in {"paused", "failed"}:
                raise WorkflowError("telegram.already_started")
            self.control(identifier, action)
        elif action == "retry_send" and request.phase == "completed":
            if request.delivery not in {"failed", "uncertain", "sent", "paused"}:
                raise WorkflowError("telegram.already_started")
            request.delivery, request.error, request.dirty = "ready", "", True
        elif action == "stop_send" and self.delivering == request.id:
            self.delivery_cancel.set()
        elif action == "retry_post" and request.phase == "completed" and request.delivery == "sent":
            if request.post_state in {"ready", "preparing", "sending"}:
                raise WorkflowError("telegram.already_started")
            request.post_state, request.post_error, request.dirty = "ready", "", True
        elif action == "publish" and request.phase == "completed" and self.publishing is not None:
            self.publishing.begin(self._cancel, request)
        else:
            cycle_request(request, action)
        self.store.flush()

    def render(self, request):
        text, options = self.text, request.options
        body = [
            text("telegram.request_title", id=request.id[:6]),
            request.title[:200],
            request.url[:700],
            text("telegram.phase." + request.phase),
        ]
        keyboard = []

        def button(action, label):
            return {"text": label, "callback_data": f"vot:{request.id}:{action}"}

        if request.phase == "configure":
            body += [text("telegram.options_hint"), text("telegram.online_voice_consent")]
            keyboard.append(
                [
                    button("mode", text("mode." + options.mode)),
                    button("quality", text("quality." + options.quality)),
                ]
            )
            if options.mode != "download":
                voice = (
                    options.audio.engine + "_" + options.audio.gender
                    if options.audio.generate_voice
                    else "none"
                )
                keyboard += [
                    [
                        button("target_language", text("target." + options.target_language)),
                        button("whisper_model", "Whisper: " + options.whisper_model),
                    ],
                    [
                        button("voice", text("telegram.voice." + voice)),
                        button(
                            "mute",
                            text(
                                "telegram.muted"
                                if options.audio.mute_original
                                else "telegram.original"
                            ),
                        ),
                    ],
                    [
                        button("subtitle_style", text("subtitle_style." + options.subtitle_style)),
                    ],
                ]
            keyboard.append(
                [button("start", text("telegram.begin")), button("cancel", text("close.cancel"))]
            )
        elif request.phase in {"queued", "running", "starting"}:
            body.append(
                text("step." + request.stage)
                + (f" · {request.percent}%" if request.percent is not None else "")
            )
            keyboard.append([button("pause", text("queue.pause"))])
        elif request.phase in {"failed", "paused"}:
            keyboard.append([button("resume", text("telegram.resume"))])
        elif request.phase == "completed":
            if self.publishing is not None and request.artifact:
                keyboard.append([button("publish", text("tgpub.open"))])
            body.append(text("telegram.delivery." + (request.delivery or "ready")))
            if request.delivery in {"failed", "uncertain", "sent", "paused"}:
                keyboard.append([button("retry_send", text("telegram.retry_send"))])
            elif request.delivery in {"preparing", "sending"}:
                keyboard.append([button("stop_send", text("telegram.stop_send"))])
            if request.delivery == "sent":
                body.append(text("telegram.post_state." + (request.post_state or "available")))
                if request.post_source:
                    body.append(text("telegram.post_source." + request.post_source))
                if request.post_error:
                    body.append(request.post_error[:600])
                if request.post_state not in {"ready", "preparing", "sending"}:
                    keyboard.append([button("retry_post", text("telegram.retry_post"))])
        if request.error:
            body.append(request.error[:1000])
        return "\n".join(body), {"inline_keyboard": keyboard}

    def _commands(self):
        for _ in range(200):
            try:
                kind, identifier, values = self.commands.get_nowait()
            except Empty:
                break
            if kind == "pair":
                self.pair()
                continue
            request = self.store.requests.get(identifier)
            if request is None or not self._owned(request):
                continue
            if kind == "job":
                if request.phase == "completed" and request.artifact:
                    # A later desktop re-export uses the same queue id, but is
                    # not a new remote command. Keep this request's committed result.
                    continue
                # Terminal upload state must survive later desktop progress snapshots.
                if request.delivery == "sent":
                    continue
                values["dirty"] = True
                if values.get("phase") not in {None, "completed", "failed"}:
                    values["notified_phase"] = ""
                if values.get("phase") == "completed" and not request.delivery:
                    values["delivery"] = "ready"
                self.store.update(identifier, **values)

    def _flush_messages(self, cancel):
        if (
            not self.store.settings.owner_id
            or self.clock() - self._last_menu < 1.2
            or self.clock() < self._messages_after
        ):
            return
        chat_id = self.store.settings.owner_id
        if self.messages:
            self.api.call(
                "sendMessage", {"chat_id": chat_id, "text": self.messages[0][:4000]}, cancel=cancel
            )
            self.messages.popleft()
            self._last_menu = self.clock()
            return
        for request in list(self.store.requests.values()):
            if (
                self._owned(request)
                and request.phase in {"completed", "failed"}
                and request.notified_phase != request.phase
            ):
                self.api.call(
                    "sendMessage",
                    {
                        "chat_id": chat_id,
                        "text": self.text("telegram.notice_" + request.phase, id=request.id[:6]),
                    },
                    cancel=cancel,
                )
                self.store.update(request.id, notified_phase=request.phase)
                self._last_menu = self.clock()
                return
        for request in sorted(
            list(self.store.requests.values()),
            key=lambda r: (bool(r.message_id), self._menu_times.get(r.id, 0)),
        ):
            if not self._owned(request) or not request.dirty:
                continue
            body, keyboard = self.render(request)
            params = {"chat_id": chat_id, "text": body, "reply_markup": keyboard}
            if request.message_id:
                params["message_id"] = request.message_id
            try:
                result = self.api.call(
                    "editMessageText" if request.message_id else "sendMessage",
                    params,
                    cancel=cancel,
                )
            except WorkflowError as error:
                if (
                    request.message_id
                    and error.key == "telegram.api_error"
                    and error.params.get("code") == 400
                ):
                    # The owner may delete the old menu; create a replacement
                    # instead of letting an uneditable message block all polling.
                    params.pop("message_id", None)
                    result = self.api.call("sendMessage", params, cancel=cancel)
                else:
                    raise
            if isinstance(result, dict) and type(result.get("message_id")) is int:
                request.message_id = result["message_id"]
            request.dirty = False
            self.store.flush()
            self._last_menu = self.clock()
            self._menu_times[request.id] = self.clock()
            break

    def _deliver(self, identifier, cancel):
        request = self.store.requests[identifier]
        if not self._owned(request):
            return
        source, directory = Path(request.artifact).resolve(), Path(request.directory).resolve()
        sending = False
        try:
            self.authorize()
            if not source.is_relative_to(directory) or not source.is_file():
                raise WorkflowError("telegram.result_missing")
            self.store.update(identifier, delivery="preparing", dirty=True)
            destination = (
                self.store.root / "cache/telegram/media" / str(request.bot_id) / request.id
            )
            if self.gate:
                with self.gate.slot("export", "telegram-" + request.id, cancel):
                    prepared = self.prepare_video(
                        source, destination, cancel, compress=self.store.settings.compress
                    )
            else:
                prepared = self.prepare_video(
                    source, destination, cancel, compress=self.store.settings.compress
                )
            self.authorize()
            check_cancel(cancel)
            network_policy().require_internet()
            self.store.update(identifier, delivery="sending", dirty=True)
            sending = True
            method = "sendVideo" if prepared.suffix.lower() == ".mp4" else "sendDocument"
            params = {
                "chat_id": str(request.owner_id),
                "caption": self.text("telegram.result_caption", id=request.id[:6])
                + "\n"
                + request.title[:200],
            }
            if method == "sendVideo":
                params["supports_streaming"] = "true"
            result = self.api.call(method, params, cancel=cancel, video=prepared)
            if not isinstance(result, dict) or type(result.get("message_id")) is not int:
                raise WorkflowError("telegram.api_error", code=0)
            self.store.update(
                identifier,
                delivery="sent",
                error="",
                dirty=True,
                delivery_message_id=result["message_id"],
            )
        except Cancelled:
            manual = (
                isinstance(cancel, DeliveryCancel)
                and cancel.local.is_set()
                and not cancel.stop.is_set()
            )
            self.store.update(
                identifier,
                delivery="uncertain" if sending else "paused" if manual else "ready",
                dirty=True,
            )
        except WorkflowError as error:
            uncertain = sending and (
                error.key.startswith("network.")
                or error.key in {"telegram.network_error", "telegram.api_error"}
            )
            self.store.update(
                identifier,
                delivery="uncertain" if uncertain else "failed",
                dirty=True,
                error=self.text(error.key, **error.params),
            )
        except Exception:
            self.store.update(
                identifier,
                delivery="uncertain" if sending else "failed",
                dirty=True,
                error=self.text("telegram.delivery_error"),
            )

    def _deliver_post(self, identifier, cancel):
        request = self.store.requests[identifier]
        if not self._owned(request) or request.delivery != "sent":
            return
        sending = False
        try:
            self.authorize()
            self.store.update(identifier, post_state="preparing", post_error="", dirty=True)
            if not request.post_title or not request.post_hashtags:
                self._report(Progress("telegram", message="telegram.post_preparing"))
                title, tags, source = self.prepare_post(request, self._report, cancel)
                title, tags, source = post_fields(title, [tags], source)
                if not title or not tags or source not in {"ai", "saved", "original"}:
                    raise WorkflowError("telegram.post_error")
                self.store.update(
                    identifier, post_title=title, post_hashtags=tags, post_source=source
                )
            check_cancel(cancel)
            self.authorize()
            network_policy().require_internet()
            if not self._owned(request):
                return
            params = {
                "chat_id": str(request.owner_id),
                "text": request.post_title + "\n\n" + request.post_hashtags,
                "link_preview_options": {"is_disabled": True},
                "reply_parameters": {
                    "message_id": request.delivery_message_id,
                    "allow_sending_without_reply": True,
                },
                "reply_markup": {
                    "inline_keyboard": [
                        [
                            {
                                "text": self.text("telegram.copy_post_title"),
                                "copy_text": {"text": request.post_title},
                            },
                            {
                                "text": self.text("telegram.copy_post_hashtags"),
                                "copy_text": {"text": request.post_hashtags},
                            },
                        ]
                    ]
                },
            }
            self.store.update(identifier, post_state="sending", dirty=True)
            sending = True
            try:
                response = self.api.call("sendMessage", params, cancel=cancel)
            except WorkflowError as error:
                if error.key != "telegram.api_error" or error.params.get("code") != 400:
                    raise
                # An older endpoint may reject clipboard buttons/reply metadata.
                # An explicit 400 rejected the message, so plain text is safe to retry.
                params.pop("reply_markup", None)
                params.pop("reply_parameters", None)
                response = self.api.call("sendMessage", params, cancel=cancel)
            if not isinstance(response, dict) or type(response.get("message_id")) is not int:
                raise WorkflowError("telegram.api_error", code=0)
            self.store.update(
                identifier,
                post_state="sent",
                post_message_id=response["message_id"],
                post_error="",
                dirty=True,
            )
        except Cancelled:
            self.store.update(
                identifier, post_state="uncertain" if sending else "ready", dirty=True
            )
        except WorkflowError as error:
            uncertain = sending and (
                error.key.startswith("network.")
                or error.key in {"telegram.network_error", "telegram.api_error"}
            )
            self.store.update(
                identifier,
                post_state="uncertain" if uncertain else "failed",
                post_error=self.text("telegram.post_error"),
                dirty=True,
            )
        except Exception:
            self.store.update(
                identifier,
                post_state="uncertain" if sending else "failed",
                post_error=self.text("telegram.post_error"),
                dirty=True,
            )

    def run(self, report, cancel):
        self._cancel = cancel
        self._report = report
        ready, future, pool = (
            False,
            None,
            ThreadPoolExecutor(max_workers=1, thread_name_prefix="telegram-delivery"),
        )
        post_future = None
        post_pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="telegram-post")
        try:
            while not cancel.is_set():
                try:
                    self.authorize()
                    network_policy().require_internet()
                    if not ready:
                        bot = self.api.call("getMe", cancel=cancel)
                        webhook = self.api.call("getWebhookInfo", cancel=cancel)
                        if (
                            not isinstance(bot, dict)
                            or type(bot.get("id")) is not int
                            or not bot.get("is_bot")
                        ):
                            raise WorkflowError("telegram.token_invalid")
                        if not isinstance(webhook, dict) or webhook.get("url"):
                            raise WorkflowError("telegram.webhook_active")
                        settings = self.store.settings
                        owner = settings.owner_id if settings.bot_id == bot["id"] else 0
                        self.store.save_settings(
                            replace(
                                settings,
                                bot_id=bot["id"],
                                owner_id=owner,
                                username=bot.get("username", ""),
                            )
                        )
                        ready = True
                        if not owner:
                            self.pair()
                        else:
                            report(
                                Progress(
                                    "telegram",
                                    message="telegram.connected",
                                    params={"owner": owner},
                                )
                            )
                        for request in list(self.store.requests.values()):
                            if self._owned(request) and request.phase in {
                                "starting",
                                "queued",
                                "running",
                                "paused",
                                "failed",
                            }:
                                self.control(request.id, "restore")
                    self._commands()
                    if self.publishing is not None:
                        self.publishing.tick(cancel)
                    try:
                        self._flush_messages(cancel)
                    except WorkflowError as error:
                        if error.key.startswith("network.") or error.key in {
                            "telegram.token_invalid",
                            "telegram.network_error",
                            "telegram.conflict",
                        }:
                            raise
                        report(Progress("telegram", message=error.key, params=error.params))
                        self._messages_after = self.clock() + max(
                            3, error.params.get("retry_after", 5)
                        )
                    if future is not None and future.done():
                        future.result()
                        future, self.delivering = None, ""
                    if post_future is not None and post_future.done():
                        post_future.result()
                        post_future = None
                    if post_future is None:
                        posting = next(
                            (
                                r
                                for r in self.store.requests.values()
                                if self._owned(r)
                                and r.phase == "completed"
                                and r.delivery == "sent"
                                and r.post_state == "ready"
                            ),
                            None,
                        )
                        if posting:
                            post_future = post_pool.submit(self._deliver_post, posting.id, cancel)
                    if future is None:
                        waiting = next(
                            (
                                r
                                for r in self.store.requests.values()
                                if self._owned(r)
                                and r.phase == "completed"
                                and r.delivery == "ready"
                                and r.notified_phase == "completed"
                            ),
                            None,
                        )
                        if waiting:
                            self.delivering = waiting.id
                            self.delivery_cancel = Event()
                            future = pool.submit(
                                self._deliver,
                                waiting.id,
                                DeliveryCancel(cancel, self.delivery_cancel),
                            )
                    updates = self.api.call(
                        "getUpdates",
                        {
                            "offset": self.store.offset,
                            "timeout": 2,
                            "limit": 30,
                            "allowed_updates": ["message", "callback_query"],
                        },
                        cancel=cancel,
                    )
                    if not isinstance(updates, list):
                        raise WorkflowError("telegram.api_error", code=0)
                    for update in updates:
                        check_cancel(cancel)
                        if isinstance(update, dict):
                            self.process_update(update)
                            query = update.get("callback_query", {})
                            if (
                                isinstance(query, dict)
                                and query.get("id")
                                and self.store.settings.owner_id == query.get("from", {}).get("id")
                            ):
                                try:
                                    self.api.call(
                                        "answerCallbackQuery",
                                        {"callback_query_id": query["id"]},
                                        cancel=cancel,
                                    )
                                except WorkflowError:
                                    pass
                except Cancelled:
                    if cancel.is_set():
                        break
                    report(Progress("telegram", message="telegram.wait_network"))
                    cancel.wait(2)
                except WorkflowError as error:
                    report(Progress("telegram", message=error.key, params=error.params))
                    if error.key in {
                        "telegram.token_invalid",
                        "telegram.conflict",
                        "telegram.webhook_active",
                    }:
                        break
                    cancel.wait(error.params.get("retry_after", 3))
        finally:
            self.delivery_cancel.set()
            pool.shutdown(wait=True, cancel_futures=True)
            post_pool.shutdown(wait=True, cancel_futures=True)
            self.store.flush()
