"""POST credentials only to the pinned Apps Script deployment; handle Google's content redirect."""

import asyncio
from threading import Event
from urllib.parse import urljoin, urlsplit

import httpx

from video_ai_studio.domain.workflow import WorkflowError, check_cancel
from video_ai_studio.services.connectivity import network_policy


class LicenseTransport:
    def __init__(self, transport=None):
        self.transport = transport

    def request(self, endpoint: str, payload: dict, cancel: Event) -> str:
        try:
            network_policy().require_connection()
        except WorkflowError:
            raise WorkflowError("license.network") from None

        async def perform():
            async with httpx.AsyncClient(
                timeout=httpx.Timeout(12, connect=5), trust_env=False, transport=self.transport
            ) as client:

                async def send():
                    response = await client.post(endpoint, json=payload)
                    for _ in range(4):
                        if response.status_code not in {301, 302, 303, 307, 308}:
                            break
                        location = urljoin(str(response.url), response.headers.get("location", ""))
                        url = urlsplit(location)
                        if (
                            url.scheme != "https"
                            or url.hostname
                            not in {"script.google.com", "script.googleusercontent.com"}
                            or url.port not in {None, 443}
                            or url.username
                            or url.password
                        ):
                            raise WorkflowError("license.network")
                        # Never forward credentials in a redirect body or URL.
                        response = await client.get(location)
                    response.raise_for_status()
                    if len(response.content) > 20000:
                        raise WorkflowError("license.bad_response")
                    data = response.json()
                    if not isinstance(data, dict) or not isinstance(data.get("token"), str):
                        raise WorkflowError("license.network")
                    return data["token"]

                task = asyncio.create_task(send())
                try:
                    while not task.done():
                        check_cancel(cancel)
                        await asyncio.sleep(0.1)
                    check_cancel(cancel)
                    return await task
                finally:
                    if not task.done():
                        task.cancel()
                    await asyncio.gather(task, return_exceptions=True)

        try:
            return asyncio.run(perform())
        except (httpx.HTTPError, ValueError, TypeError):
            raise WorkflowError("license.network") from None
