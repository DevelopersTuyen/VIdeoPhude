"""System-browser OAuth: Google desktop PKCE and a secret-free Meta broker client."""

import base64
import hashlib
import hmac
import json
import re
import secrets
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlencode, urlsplit
from uuid import uuid4

import httpx

from video_ai_studio.domain.social import SocialAccount
from video_ai_studio.domain.workflow import Progress, WorkflowError, check_cancel
from video_ai_studio.services.connectivity import network_policy
from video_ai_studio.storage.jobs import write_json

GOOGLE_SCOPES = "https://www.googleapis.com/auth/youtube.upload https://www.googleapis.com/auth/youtube.readonly"


def challenge(verifier):
    return (
        base64.urlsafe_b64encode(hashlib.sha256(verifier.encode("ascii")).digest())
        .rstrip(b"=")
        .decode("ascii")
    )


def validate_config(data):
    if not isinstance(data, dict) or set(data) - {
        "youtube_client_id",
        "youtube_client_secret",
        "facebook_broker",
    }:
        raise WorkflowError("social.config_error")
    result = {
        key: str(data.get(key, "")).strip()
        for key in ("youtube_client_id", "youtube_client_secret", "facebook_broker")
    }
    if result["youtube_client_id"] and not re.fullmatch(
        r"[A-Za-z0-9_-]+\.apps\.googleusercontent\.com", result["youtube_client_id"]
    ):
        raise WorkflowError("social.config_error")
    if len(result["youtube_client_secret"]) > 300 or any(
        c.isspace() for c in result["youtube_client_secret"]
    ):
        raise WorkflowError("social.config_error")
    if result["facebook_broker"] and not re.fullmatch(
        r"https://script\.google\.com/macros/s/[A-Za-z0-9_-]+/exec", result["facebook_broker"]
    ):
        raise WorkflowError("social.config_error")
    return result


def load_social_config(root):
    from video_ai_studio.branding import LOGO_PATH

    path = Path(root) / "config/social-app.json"
    if not path.exists():
        path = LOGO_PATH.parent / "social-app.json"
    try:
        if not path.exists():
            return validate_config({})
        if path.stat().st_size > 8192:
            raise ValueError()
        return validate_config(json.loads(path.read_text(encoding="utf8")))
    except (OSError, ValueError, TypeError):
        raise WorkflowError("social.config_error") from None


def save_social_config(root, data):
    write_json(Path(root) / "config/social-app.json", validate_config(data))


class SocialHttp:
    """Never follow an upload redirect or expose response bodies/tokens in errors."""

    def __init__(self, client=None, policy=None):
        self.client = client
        self.policy = policy or network_policy()

    def request(self, method, url, cancel, **kwargs):
        parsed = urlsplit(url)
        if (
            parsed.scheme != "https"
            or parsed.username
            or parsed.password
            or parsed.port not in (443, None)
            or parsed.hostname
            not in {
                "accounts.google.com",
                "oauth2.googleapis.com",
                "www.googleapis.com",
                "youtube.googleapis.com",
                "graph.facebook.com",
                "graph-video.facebook.com",
                "rupload.facebook.com",
                "script.google.com",
                "script.googleusercontent.com",
            }
        ):
            raise WorkflowError("social.endpoint_error")
        with self.policy.operation(cancel):
            try:
                if self.client:
                    response = self.client.request(
                        method, url, follow_redirects=False, timeout=45, **kwargs
                    )
                else:
                    with httpx.Client(
                        timeout=httpx.Timeout(45, connect=10), follow_redirects=False
                    ) as client:
                        response = client.request(method, url, **kwargs)
                check_cancel(cancel)
                if len(response.content) > 2_000_000:
                    raise WorkflowError("social.service_error")
                if response.status_code == 401:
                    raise WorkflowError("social.reconnect")
                if response.status_code == 403:
                    raise WorkflowError("social.permission_error")
                if response.status_code == 429:
                    raise WorkflowError("social.rate_limit")
                if response.status_code in {404, 410} and "/upload/" in parsed.path:
                    raise WorkflowError("social.session_expired")
                if response.status_code >= 400:
                    try:
                        error = response.json().get("error", {})
                        if isinstance(error, dict) and error.get("code") == 190:
                            raise WorkflowError("social.reconnect")
                        if isinstance(error, dict) and error.get("status") == "RESOURCE_EXHAUSTED":
                            raise WorkflowError("social.rate_limit")
                        if (
                            response.status_code == 400
                            and response.json().get("error") == "invalid_grant"
                        ):
                            raise WorkflowError("social.reconnect")
                    except (ValueError, TypeError, AttributeError):
                        pass
                    raise WorkflowError("social.service_error")
                return response
            except httpx.HTTPError:
                check_cancel(cancel)
                raise WorkflowError("social.network_error") from None

    def data(self, method, url, cancel, **kwargs):
        response = self.request(method, url, cancel, **kwargs)
        try:
            value = response.json()
            if not isinstance(value, dict) or value.get("error"):
                raise ValueError()
            return value
        except (ValueError, TypeError):
            raise WorkflowError("social.service_error") from None


class LoopbackConsent:
    """One ephemeral IPv4 loopback listener; validates Host, callback path and state."""

    def __init__(self, state):
        owner = self
        self.result = None

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *_):
                pass

            def do_GET(self):
                parts = urlsplit(self.path)
                values = parse_qs(parts.query)
                valid = (
                    len(self.path) < 8192
                    and parts.path == "/callback"
                    and self.headers.get("Host") == f"127.0.0.1:{owner.server.server_port}"
                    and len(values.get("state", [])) == 1
                    and hmac.compare_digest(values["state"][0], state)
                )
                self.send_response(200 if valid else 400)
                self.send_header("Content-Type", "text/plain; charset=utf-8")
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                if valid and owner.result is None:
                    owner.result = values
                self.wfile.write(
                    b"Video.O.T: You can close this tab and return to the application."
                    if valid
                    else b"Invalid callback."
                )

        self.server = HTTPServer(("127.0.0.1", 0), Handler)
        self.server.timeout = 0.25
        self.redirect = f"http://127.0.0.1:{self.server.server_port}/callback"

    def wait(self, cancel, timeout=240):
        deadline = time.monotonic() + timeout
        while self.result is None:
            check_cancel(cancel)
            if time.monotonic() > deadline:
                raise WorkflowError("social.login_timeout")
            self.server.handle_request()
        if self.result.get("error") or len(self.result.get("code", [])) != 1:
            raise WorkflowError("social.login_denied")
        return self.result["code"][0]

    def close(self):
        self.server.server_close()


class SocialAuth:
    def __init__(self, store, http=None, clock=time.time, listener=LoopbackConsent):
        self.store = store
        self.http = http or SocialHttp()
        self.clock = clock
        self.listener = listener

    def connect(self, platform, config, report, cancel):
        config = validate_config(config)
        self.http.policy.require_internet()
        if platform == "youtube":
            return self._youtube(config, report, cancel)
        if platform == "facebook_page":
            return self._facebook(config, report, cancel)
        raise WorkflowError("social.invalid")

    def _youtube(self, config, report, cancel):
        if not config["youtube_client_id"]:
            raise WorkflowError("social.not_configured")
        state, verifier = secrets.token_urlsafe(32), secrets.token_urlsafe(48)
        receiver = self.listener(state)
        try:
            values = {
                "client_id": config["youtube_client_id"],
                "redirect_uri": receiver.redirect,
                "response_type": "code",
                "scope": GOOGLE_SCOPES,
                "state": state,
                "code_challenge": challenge(verifier),
                "code_challenge_method": "S256",
                "access_type": "offline",
                "prompt": "consent select_account",
            }
            url = "https://accounts.google.com/o/oauth2/v2/auth?" + urlencode(values)
            report(Progress("social", message="social.connect_browser", params={"url": url}))
            code = receiver.wait(cancel)
            token = self.http.data(
                "POST",
                "https://oauth2.googleapis.com/token",
                cancel,
                data={
                    "client_id": config["youtube_client_id"],
                    "client_secret": config["youtube_client_secret"],
                    "code": code,
                    "code_verifier": verifier,
                    "redirect_uri": receiver.redirect,
                    "grant_type": "authorization_code",
                },
            )
            if not token.get("access_token") or not token.get("refresh_token"):
                raise WorkflowError("social.reconnect")
            data = self.http.data(
                "GET",
                "https://www.googleapis.com/youtube/v3/channels",
                cancel,
                params={"part": "snippet", "mine": "true"},
                headers={"Authorization": "Bearer " + token["access_token"]},
            )
            items = data.get("items", [])
            if len(items) != 1:
                raise WorkflowError("social.no_channel")
            row = items[0]
            account = SocialAccount(
                uuid4().hex, "youtube", row["id"], row["snippet"]["title"][:200]
            )
            credentials = {
                "access_token": token["access_token"],
                "refresh_token": token["refresh_token"],
                "expires": self.clock() + int(token.get("expires_in", 3600)),
                "client_id": config["youtube_client_id"],
                "client_secret": config["youtube_client_secret"],
            }
            self.store.add_accounts([(account, credentials)])
            return self.store.list_accounts()
        finally:
            receiver.close()

    def _broker(self, url, payload, cancel):
        response = self.http.request("POST", url, cancel, json=payload)
        # Apps Script ContentService redirects to a one-time googleusercontent URL.
        for _ in range(3):
            if response.status_code not in {302, 303}:
                break
            target = response.headers.get("Location", "")
            if urlsplit(target).hostname != "script.googleusercontent.com":
                raise WorkflowError("social.endpoint_error")
            response = self.http.request("GET", target, cancel)
        try:
            data = response.json()
            if not isinstance(data, dict):
                raise WorkflowError("social.broker_error")
            if data.get("error"):
                raise WorkflowError(
                    "social.login_denied"
                    if data.get("error") == "denied"
                    else "social.broker_error"
                )
            return data
        except ValueError:
            raise WorkflowError("social.broker_error") from None

    def _facebook(self, config, report, cancel):
        url = config["facebook_broker"]
        if not url:
            raise WorkflowError("social.not_configured")
        identifier, verifier = secrets.token_urlsafe(32), secrets.token_urlsafe(48)
        start = self._broker(
            url, {"action": "begin", "id": identifier, "challenge": challenge(verifier)}, cancel
        )
        auth_url = start.get("url", "")
        if not re.fullmatch(r"https://www\.facebook\.com/v[0-9]+\.0/dialog/oauth\?.+", auth_url):
            raise WorkflowError("social.endpoint_error")
        report(Progress("social", message="social.connect_browser", params={"url": auth_url}))
        deadline = time.monotonic() + 240
        while time.monotonic() < deadline:
            check_cancel(cancel)
            if cancel.wait(3):
                check_cancel(cancel)
            data = self._broker(
                url, {"action": "poll", "id": identifier, "verifier": verifier}, cancel
            )
            if data.get("pending"):
                continue
            rows = []
            if not isinstance(data.get("pages"), list) or not 1 <= len(data["pages"]) <= 25:
                raise WorkflowError("social.no_page")
            for page in data["pages"]:
                account = SocialAccount(
                    uuid4().hex, "facebook_page", str(page["id"]), str(page["name"])[:200]
                )
                if (
                    not page.get("access_token")
                    or not data.get("user_token")
                    or not re.fullmatch(r"[0-9]+", str(data.get("app_id", "")))
                ):
                    raise WorkflowError("social.broker_error")
                rows.append(
                    (
                        account,
                        {
                            "access_token": page["access_token"],
                            "user_token": data["user_token"],
                            "app_id": data["app_id"],
                            "graph_version": data["graph_version"],
                            "expires": self.clock() + int(data.get("expires_in", 3600)),
                        },
                    )
                )
            self.store.add_accounts(rows)
            try:
                self._broker(url, {"action": "ack", "id": identifier, "verifier": verifier}, cancel)
            except WorkflowError:
                pass  # Saved locally; a lost acknowledgement must not pretend login failed.
            return self.store.list_accounts()
        raise WorkflowError("social.login_timeout")

    def token(self, identifier, cancel, *, user=False):
        account, credentials = self.store.account(identifier)
        if account.platform == "youtube" and credentials.get("expires", 0) <= self.clock() + 60:
            data = self.http.data(
                "POST",
                "https://oauth2.googleapis.com/token",
                cancel,
                data={
                    "client_id": credentials["client_id"],
                    "client_secret": credentials.get("client_secret", ""),
                    "refresh_token": credentials["refresh_token"],
                    "grant_type": "refresh_token",
                },
            )
            if not data.get("access_token"):
                raise WorkflowError("social.reconnect")
            credentials.update(
                access_token=data["access_token"],
                expires=self.clock() + int(data.get("expires_in", 3600)),
            )
            self.store.credentials(identifier, credentials)
        if account.platform == "facebook_page" and credentials.get("expires", 0) <= self.clock():
            raise WorkflowError("social.reconnect")
        token = credentials.get("user_token" if user else "access_token")
        if not isinstance(token, str) or not token or len(token) > 8192:
            raise WorkflowError("social.reconnect")
        return token
