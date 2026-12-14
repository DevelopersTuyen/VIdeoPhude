"""Telegram Bot API client: no redirects, no raw URL/token errors, cancellable requests."""

import asyncio
from threading import Event, Lock
from time import monotonic, sleep

from video_ai_studio.domain.telegram import TELEGRAM_UPLOAD_LIMIT, bot_token
from video_ai_studio.domain.workflow import WorkflowError, check_cancel
from video_ai_studio.services.connectivity import network_policy


class TelegramAPI:
    def __init__(self, token, *, transport=None):
        self._token = bot_token(token)
        self.transport = transport
        self._send_lock = Lock()
        self._next_send = 0

    def call(self, method, params=None, *, cancel, video=None):
        import httpx

        methods = {
            "getMe",
            "getWebhookInfo",
            "getUpdates",
            "sendMessage",
            "editMessageText",
            "answerCallbackQuery",
            "sendVideo",
            "sendDocument",
        }
        if method not in methods:
            raise ValueError("Unknown Telegram method")
        network_policy().require_internet()
        check_cancel(cancel)
        if method in {"sendMessage", "editMessageText", "sendVideo", "sendDocument"}:
            with self._send_lock:
                scheduled = max(monotonic(), self._next_send)
                self._next_send = scheduled + 1.1
            while monotonic() < scheduled:
                check_cancel(cancel)
                network_policy().require_internet()
                sleep(min(0.1, max(0, scheduled - monotonic())))
        if video is not None and (
            not video.is_file() or not 0 < video.stat().st_size <= TELEGRAM_UPLOAD_LIMIT
        ):
            raise WorkflowError("telegram.file_large")

        async def request():
            async with httpx.AsyncClient(
                transport=self.transport,
                follow_redirects=False,
                timeout=httpx.Timeout(120 if video else 12, connect=6),
            ) as client:
                url = "https://api.telegram.org/bot" + self._token + "/" + method
                if video is not None:
                    with video.open("rb") as stream:
                        field = "video" if method == "sendVideo" else "document"
                        response = await client.post(
                            url,
                            data=params,
                            files={
                                field: (
                                    video.name,
                                    stream,
                                    "video/mp4" if field == "video" else "application/octet-stream",
                                )
                            },
                        )
                else:
                    response = await client.post(url, json=params or {})
                try:
                    body = response.json()
                    if not isinstance(body, dict):
                        raise ValueError()
                except ValueError:
                    raise WorkflowError("telegram.api_error", code=response.status_code) from None
                if response.status_code == 200 and body.get("ok") is True:
                    return body.get("result")
                code = body.get("error_code", response.status_code)
                if (
                    code == 400
                    and "message is not modified" in str(body.get("description", "")).lower()
                ):
                    return True
                key = {
                    401: "telegram.token_invalid",
                    403: "telegram.forbidden",
                    409: "telegram.conflict",
                    413: "telegram.file_large",
                    429: "telegram.rate_limited",
                }.get(code, "telegram.api_error")
                retry = body.get("parameters", {}).get("retry_after", 5)
                raise WorkflowError(key, code=code, retry_after=max(1, min(3600, int(retry))))

        async def run():
            local_cancel = Event()
            with network_policy().operation(local_cancel):
                task = asyncio.create_task(request())
                try:
                    while not task.done():
                        check_cancel(cancel)
                        network_policy().require_internet()
                        check_cancel(local_cancel)
                        await asyncio.wait({task}, timeout=0.1)
                    check_cancel(cancel)
                    return await task
                finally:
                    if not task.done():
                        task.cancel()
                    await asyncio.gather(task, return_exceptions=True)

        try:
            return asyncio.run(run())
        except (httpx.HTTPError, OSError):
            # httpx exception strings contain the Bot Token in the request URL.
            raise WorkflowError("telegram.network_error") from None
        except (ValueError, TypeError, AttributeError):
            raise WorkflowError("telegram.api_error", code=0) from None
