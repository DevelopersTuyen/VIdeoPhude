"""Non-blocking OS change notifications and TLS reachability checks, without user content."""

from PySide6.QtCore import QObject, QTimer, QUrl, Signal
from PySide6.QtNetwork import QNetworkAccessManager, QNetworkInformation, QNetworkRequest

from video_ai_studio.services.connectivity import network_policy


class ConnectivityMonitor(QObject):
    changed = Signal(str)
    CHECKS = ("https://www.microsoft.com/", "https://www.google.com/")

    def __init__(self, parent=None):
        super().__init__(parent)
        self.policy = network_policy()
        self.manager = QNetworkAccessManager(self)
        self.reply = None
        self._index = 0
        self._closed = False
        self.timer = QTimer(self)
        self.timer.setInterval(15000)
        self.timer.timeout.connect(self.check)
        self.info = None
        if QNetworkInformation.loadDefaultBackend():
            self.info = QNetworkInformation.instance()
            self.info.reachabilityChanged.connect(self._os_changed)
            self.info.isBehindCaptivePortalChanged.connect(self._os_changed)
        self.timer.start()
        QTimer.singleShot(0, self.check)

    def _set(self, mode):
        changed = self.policy.mode != mode
        self.policy.set_mode(mode)
        if changed:
            self.changed.emit(mode)

    def _os_offline(self):
        return self.info is not None and (
            self.info.isBehindCaptivePortal()
            or self.info.reachability()
            in {
                QNetworkInformation.Reachability.Disconnected,
            }
        )

    def _os_changed(self, *_):
        if self._os_offline():
            self._set("offline")
            if self.reply:
                self.reply.abort()
        else:
            if self.info and self.info.reachability() in {
                QNetworkInformation.Reachability.Local,
                QNetworkInformation.Reachability.Site,
            }:
                self._set("offline")
            self.check()

    def check(self):
        if self._closed or self.reply is not None:
            return
        if self._os_offline():
            self._set("offline")
            return
        self._index = 0
        self._request()

    def _request(self):
        request = QNetworkRequest(QUrl(self.CHECKS[self._index]))
        request.setTransferTimeout(4000)
        request.setAttribute(
            QNetworkRequest.Attribute.RedirectPolicyAttribute,
            QNetworkRequest.RedirectPolicy.ManualRedirectPolicy,
        )
        self.reply = self.manager.head(request)
        self.reply.finished.connect(self._finished)

    def _finished(self):
        reply, self.reply = self.reply, None
        if reply is None:
            return
        status = reply.attribute(QNetworkRequest.Attribute.HttpStatusCodeAttribute)
        valid = isinstance(status, int) and 200 <= status < 400
        reply.deleteLater()
        if self._closed:
            return
        if self._os_offline():
            self._set("offline")
        elif valid:
            self._set("online")
        elif self._index + 1 < len(self.CHECKS):
            self._index += 1
            self._request()
        else:
            self._set("offline")

    def close(self):
        self._closed = True
        self.timer.stop()
        if self.reply:
            self.reply.abort()


_monitor = None


def install_monitor(parent):
    global _monitor
    _monitor = ConnectivityMonitor(parent)
    return _monitor


def connectivity_monitor():
    return _monitor
