"""License state machine: online authority, signed offline grace and explicit denial latch."""

import hashlib
import re
import secrets
import time
from dataclasses import dataclass
from threading import Event, Lock, RLock

from video_ai_studio.domain.workflow import WorkflowError
from video_ai_studio.licensing.protocol import LicensePolicy, verify_token
from video_ai_studio.licensing.storage import LicenseStore, device_id
from video_ai_studio.licensing.transport import LicenseTransport
from video_ai_studio.services.connectivity import network_policy


@dataclass(frozen=True)
class LicenseStatus:
    kind: str
    allowed: bool = False
    customer: str = ""
    plan: str = ""
    license_exp: int | None = None
    offline_until: int | None = None
    transfer_after: int | None = None
    online: bool = False


class LicenseManager:
    def __init__(
        self,
        policy: LicensePolicy,
        store: LicenseStore | None = None,
        transport: LicenseTransport | None = None,
        device: str | None = None,
        clock=time.time,
        monotonic=time.monotonic,
    ):
        self.policy = policy
        self.store = store or LicenseStore(policy.product_id)
        self.transport = transport or LicenseTransport()
        self.device = device or (device_id() if policy.enabled else "")
        self.clock, self.monotonic = clock, monotonic
        self._state_lock, self._operation = RLock(), Lock()
        self._anchor = None
        self._online = False
        self._load_error = False
        self._state = {}
        if policy.enabled:
            try:
                self._state = self.store.read()
            except WorkflowError:
                self._load_error = True

    @property
    def has_credentials(self) -> bool:
        return bool(self._state.get("license_key") and self._state.get("device_secret"))

    @property
    def saved_key(self) -> str:
        with self._state_lock:
            return str(self._state.get("license_key", ""))

    @staticmethod
    def _normalize_key(key: str) -> str:
        key = re.sub(r"\s+", "", key).upper()
        if not re.fullmatch(r"[A-Z0-9-]{20,100}", key):
            raise WorkflowError("license.invalid_key")
        return key

    def _store_key(self, key: str) -> None:
        if key == self._state.get("license_key") and self.has_credentials:
            return
        state = {
            "license_key": key,
            # Retain this machine's proof when a Key is removed/re-entered. Losing
            # it would make the server reject an already bound Key on this PC.
            "device_secret": self._state.get("device_secret") or secrets.token_hex(32),
            "last_seen": self._state.get("last_seen", 0),
            "pending_activation": True,
        }
        self.store.write(state)
        self._state = state
        self._anchor = None
        self._online = self._load_error = False

    def save_key(self, key: str) -> LicenseStatus:
        key = self._normalize_key(key)
        if not self.policy.enabled:
            raise WorkflowError("license.development")
        if not self._operation.acquire(blocking=False):
            raise WorkflowError("license.busy")
        try:
            with self._state_lock:
                if self.saved_key and key != self.saved_key:
                    raise WorkflowError("license.change_key")
                self._store_key(key)
            return self.status()
        finally:
            self._operation.release()

    def clear_key(self) -> LicenseStatus:
        if not self.policy.enabled:
            raise WorkflowError("license.development")
        if not self._operation.acquire(blocking=False):
            raise WorkflowError("license.busy")
        try:
            with self._state_lock:
                state = {
                    name: self._state[name]
                    for name in ("device_secret", "last_seen")
                    if name in self._state
                }
                self.store.write(state)
                self._state = state
                self._anchor = None
                self._online = self._load_error = False
            return self.status()
        finally:
            self._operation.release()

    def mark_offline(self):
        with self._state_lock:
            self._online = False

    def _now(self) -> float:
        wall = self.clock()
        if self._anchor:
            issued, measured = self._anchor
            return issued + max(0, self.monotonic() - measured)
        if wall + 300 < float(self._state.get("last_seen", 0)):
            raise WorkflowError("license.clock")
        return wall

    def status(self) -> LicenseStatus:
        if not self.policy.enabled:
            return LicenseStatus("development", True)
        with self._state_lock:
            if self._load_error:
                return LicenseStatus("storage")
            if self._state.get("denied"):
                return LicenseStatus(
                    self._state["denied"],
                    license_exp=self._state.get("license_exp"),
                    transfer_after=self._state.get("transfer_after"),
                )
            if not self.has_credentials or not self._state.get("token"):
                return LicenseStatus("activation_required")
            try:
                claims = verify_token(
                    self._state["token"],
                    self.policy,
                    self.device,
                    hashlib.sha256(self._state["license_key"].encode("ascii")).hexdigest(),
                )
                now = self._now()
                if claims["status"] != "active":
                    return LicenseStatus("activation_required")
                end = claims.get("license_exp")
                if end is not None and now >= end:
                    return LicenseStatus("expired", license_exp=end, offline_until=claims["exp"])
                if now >= claims["exp"]:
                    return LicenseStatus(
                        "offline_expired",
                        license_exp=claims.get("license_exp"),
                        offline_until=claims["exp"],
                    )
                if now < claims["valid_from"]:
                    return LicenseStatus("not_started")
                if now - float(self._state.get("last_seen", 0)) >= 60:
                    self._state["last_seen"] = now
                    self.store.write(self._state)
                return LicenseStatus(
                    "active",
                    True,
                    str(claims.get("customer", "")),
                    str(claims.get("plan", "")),
                    end,
                    claims["exp"],
                    online=self._online,
                )
            except WorkflowError as exc:
                return LicenseStatus(exc.key.removeprefix("license."))
            except (ValueError, TypeError, KeyError):
                return LicenseStatus("bad_response")

    def require_access(self) -> None:
        status = self.status()
        if not status.allowed:
            raise WorkflowError("license." + status.kind)

    def activate(self, key: str, cancel: Event) -> LicenseStatus:
        return self._request("activate", cancel, self._normalize_key(key))

    def deactivate(self, cancel: Event) -> LicenseStatus:
        return self._request("deactivate", cancel)

    def refresh(self, cancel: Event) -> LicenseStatus:
        if not self.policy.enabled:
            return self.status()
        if not self.has_credentials:
            return LicenseStatus("activation_required")
        try:
            action = "activate" if self._state.get("pending_activation") else "validate"
            return self._request(action, cancel)
        except WorkflowError as exc:
            self._online = False
            # Only a currently valid, signed cache grants grace during transport trouble.
            if exc.key in {"license.network", "license.bad_response", "license.rate_limited"}:
                cached = self.status()
                if cached.allowed:
                    return cached
            raise

    def _request(self, action: str, cancel: Event, new_key: str | None = None) -> LicenseStatus:
        if not self.policy.enabled:
            raise WorkflowError("license.development")
        if not self._operation.acquire(blocking=False):
            raise WorkflowError("license.busy")
        try:
            with self._state_lock:
                if new_key and new_key != self._state.get("license_key"):
                    if self.status().allowed:
                        raise WorkflowError("license.change_key")
                    self._store_key(new_key)
                if not self.has_credentials:
                    raise WorkflowError("license.activation_required")
                # Persist proof before posting: retrying a lost activation response must use the same proof.
                self.store.write(self._state)
                key, secret = self._state["license_key"], self._state["device_secret"]
            nonce = secrets.token_urlsafe(24)
            token = self.transport.request(
                self.policy.endpoint,
                {
                    "version": 1,
                    "action": action,
                    "product_id": self.policy.product_id,
                    "license_key": key,
                    "device_id": self.device,
                    "device_secret": secret,
                    "nonce": nonce,
                },
                cancel,
            )
            claims = verify_token(
                token,
                self.policy,
                self.device,
                hashlib.sha256(key.encode("ascii")).hexdigest(),
                nonce,
                action,
            )
            if claims["status"] == "rate_limited":
                raise WorkflowError("license.rate_limited")
            with self._state_lock:
                self._anchor = (claims["iat"], self.monotonic())
                self._online = network_policy().connected
                self._state["last_seen"] = claims["iat"]
                self._state["denied"] = "" if claims["status"] == "active" else claims["status"]
                self._state["transfer_after"] = claims.get("transfer_after")
                self._state["license_exp"] = claims.get("license_exp")
                if claims["status"] == "active":
                    self._state["token"] = token
                    self._state.pop("pending_activation", None)
                else:
                    self._state.pop("token", None)
                    if action == "deactivate":
                        self._state.pop("pending_activation", None)
                self.store.write(self._state)
            return self.status()
        finally:
            self._operation.release()


_default_manager = None


def default_manager() -> LicenseManager:
    global _default_manager
    if _default_manager is None:
        from video_ai_studio.licensing._build_policy import POLICY

        _default_manager = LicenseManager(LicensePolicy.parse(POLICY))
    return _default_manager
