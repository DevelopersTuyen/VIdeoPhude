"""Authenticated owner operations; never send an admin secret in request bodies or redirects."""

import asyncio
import hashlib
import hmac
import json
import re
import secrets
import time
from dataclasses import dataclass
from threading import Event
from urllib.parse import urljoin, urlsplit

import httpx


class AdminError(Exception):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


def valid_sheet_url(value):
    return bool(
        re.fullmatch(
            r"https://docs\.google\.com/spreadsheets/d/[A-Za-z0-9_-]+(?:/edit(?:[?#].*)?)?",
            value,
        )
    )


@dataclass(frozen=True)
class Connection:
    endpoint: str = ""
    secret: str = ""
    spreadsheet_url: str = ""
    product_id: str = "video-o-t"

    def validate(self):
        if not re.fullmatch(
            r"https://script\.google\.com/macros/s/[A-Za-z0-9_-]+/exec", self.endpoint
        ):
            raise AdminError("configuration")
        if not re.fullmatch(r"[a-f0-9]{64}", self.secret):
            raise AdminError("configuration")
        if not re.fullmatch(r"[a-z0-9][a-z0-9-]{1,63}", self.product_id):
            raise AdminError("configuration")
        if self.spreadsheet_url and not valid_sheet_url(self.spreadsheet_url):
            raise AdminError("configuration")


def mac(payload, secret):
    return hmac.new(secret.encode("ascii"), payload.encode("utf8"), hashlib.sha256).hexdigest()


def random_key(excluded=()):
    used = {str(value).strip().upper() for value in excluded}
    for _ in range(32):
        key = "VOT-" + secrets.token_hex(32).upper()
        if key not in used:
            return key
    raise AdminError("duplicate")


class AdminClient:
    def __init__(self, connection, transport=None):
        self.connection, self.transport = connection, transport

    def call(self, operation, cancel=None, **params):
        self.connection.validate()
        cancel = cancel or Event()
        if operation == "check_key":
            used, offset = set(), 0
            for _ in range(101):
                if cancel.is_set():
                    raise AdminError("cancelled")
                page = self.call("list", cancel, query="", status="", offset=offset)
                records, total = page.get("records"), page.get("total")
                if (
                    not isinstance(records, list)
                    or type(total) is not int
                    or page.get("offset") != offset
                ):
                    raise AdminError("response")
                used.update(str(row.get("key", "")).strip().upper() for row in records)
                offset += len(records)
                if offset >= total:
                    candidate = params["key"]
                    return {"key": random_key(used) if candidate.upper() in used else candidate}
                if not records:
                    raise AdminError("response")
            raise AdminError("response")
        if operation in {"create", "save", "assign_key"}:
            # Do not send new editing semantics to a legacy deployment: its generic
            # 'invalid' error incorrectly looks like a problem with the customer's name.
            capabilities = self.call("list", cancel, offset=0, query="", status="")
            fields = params.get("fields")
            required = 4 if isinstance(fields, dict) and fields.get("shared_trial") is True else 3
            if (
                type(capabilities.get("admin_api_version")) is not int
                or capabilities["admin_api_version"] < required
            ):
                raise AdminError("upgrade")
        nonce = secrets.token_hex(24)
        request = {
            **params,
            "version": 1,
            "operation": operation,
            "product_id": self.connection.product_id,
            "timestamp": int(time.time()),
            "nonce": nonce,
        }
        payload = json.dumps(request, ensure_ascii=False, separators=(",", ":"))
        wrapper = {
            "action": "admin",
            "payload": payload,
            "signature": mac(payload, self.connection.secret),
        }

        async def perform():
            async with httpx.AsyncClient(
                timeout=httpx.Timeout(45, connect=8),
                trust_env=False,
                transport=self.transport,
            ) as client:

                async def send():
                    response = await client.post(self.connection.endpoint, json=wrapper)
                    for _ in range(4):
                        if response.status_code not in {301, 302, 303, 307, 308}:
                            break
                        target = urljoin(str(response.url), response.headers.get("location", ""))
                        url = urlsplit(target)
                        if (
                            url.scheme != "https"
                            or url.hostname
                            not in {"script.google.com", "script.googleusercontent.com"}
                            or url.port not in {None, 443}
                            or url.username
                            or url.password
                        ):
                            raise AdminError("deployment")
                        response = await client.get(target)
                    response.raise_for_status()
                    if len(response.content) > 4_000_000:
                        raise AdminError("response")
                    return response.json()

                task = asyncio.create_task(send())
                try:
                    while not task.done():
                        if cancel.is_set():
                            raise AdminError("cancelled")
                        await asyncio.sleep(0.05)
                    if cancel.is_set():
                        raise AdminError("cancelled")
                    return await task
                finally:
                    if not task.done():
                        task.cancel()
                    await asyncio.gather(task, return_exceptions=True)

        try:
            result = asyncio.run(perform())
            if not isinstance(result, dict):
                raise AdminError("response")
            if result.get("error") in {"admin_unauthorized", "admin_clock"}:
                raise AdminError(
                    "unauthorized" if result["error"] == "admin_unauthorized" else "clock"
                )
            if result.get("error") == "bad_request":
                raise AdminError("deployment")
            body = result.get("payload")
            signature = result.get("signature")
            if (
                not isinstance(body, str)
                or not isinstance(signature, str)
                or not hmac.compare_digest(mac(body, self.connection.secret), signature)
            ):
                raise AdminError("response")
            data = json.loads(body)
            if (
                data.get("version") != 1
                or data.get("nonce") != nonce
                or data.get("operation") != operation
            ):
                raise AdminError("response")
            if data.get("ok") is not True:
                allowed = {
                    "busy",
                    "replay",
                    "product",
                    "configuration",
                    "invalid",
                    "duplicate",
                    "conflict",
                    "missing",
                    "operation",
                    "server",
                    "duplicate_customer",
                    "invalid_dates",
                    "invalid_status",
                    "upgrade",
                    "license_type_immutable",
                    "trial_reset_unsupported",
                }
                raise AdminError(data.get("error") if data.get("error") in allowed else "server")
            if not isinstance(data.get("data"), dict):
                raise AdminError("response")
            return data["data"]
        except (httpx.HTTPError, ValueError, TypeError, AttributeError, UnicodeError):
            raise AdminError("network") from None
