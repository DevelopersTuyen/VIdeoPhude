"""Thread-safe Internet gate shared by UI and providers; loopback stays local."""

from contextlib import contextmanager
from ipaddress import ip_address
from threading import RLock
from urllib.parse import urlsplit

from video_ai_studio.domain.workflow import WorkflowError, check_cancel


def is_loopback(url):
    try:
        host = (urlsplit(url).hostname or "").lower().rstrip(".")
        return host == "localhost" or ip_address(host).is_loopback
    except ValueError:
        return False


class NetworkPolicy:
    def __init__(self, mode="unknown", authorize_online=None):
        self._lock = RLock()
        self.mode = mode
        self.authorize_online = authorize_online or (lambda: True)
        self._active = {}

    def set_mode(self, mode):
        if mode not in {"online", "offline", "unknown"}:
            raise ValueError(mode)
        with self._lock:
            self.mode = mode
            if mode != "online":
                for cancel in self._active.values():
                    cancel.set()

    @property
    def connected(self):
        with self._lock:
            return self.mode == "online"

    @property
    def internet_allowed(self):
        return self.connected and bool(self.authorize_online())

    def require_connection(self):
        if not self.connected:
            raise WorkflowError("network.checking" if self.mode == "unknown" else "network.offline")

    def require_internet(self):
        self.require_connection()
        if not self.authorize_online():
            raise WorkflowError("network.license_check")

    def require_url(self, url):
        if not is_loopback(url):
            self.require_internet()

    @contextmanager
    def operation(self, cancel, url=None):
        check_cancel(cancel)
        local = url is not None and is_loopback(url)
        token = object()
        if not local:
            # The license callback takes its own lock. Never invoke it while holding
            # the network lock: a license response may be reading connectivity.
            self.require_internet()
            with self._lock:
                self.require_connection()
                self._active[token] = cancel
        try:
            yield
        finally:
            with self._lock:
                self._active.pop(token, None)


_policy = NetworkPolicy()


def network_policy():
    return _policy
