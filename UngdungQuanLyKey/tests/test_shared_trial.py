"""Shared trial controls, legacy-server capability guard and in-place translation."""

import json

import httpx
import pytest
from PySide6.QtCore import QDate
from PySide6.QtWidgets import QApplication
from test_manager import CONNECTION, RECORD, response

from key_manager.client import AdminClient, AdminError
from key_manager.editor import RecordDialog
from key_manager.i18n import CATALOG
from key_manager.ui import MainWindow


@pytest.mark.parametrize("language", ["vi", "en"])
def test_shared_trial_requires_end_date_and_keeps_widgets_when_language_changes(language):
    app = QApplication.instance() or QApplication([])
    current = [language]

    def text(key, **params):
        return CATALOG[current[0]][key].format(**params)

    dialog = RecordDialog(text)
    dialog.generated("VOT-" + "A" * 64)
    dialog.lifetime.setChecked(True)
    assert dialog.save.isEnabled()
    dialog.shared_trial.setChecked(True)
    assert not dialog.lifetime.isChecked() and not dialog.lifetime.isEnabled()
    assert not dialog.save.isEnabled()
    dialog.fields["end"].setDate(dialog.fields["start"].date().addDays(6))
    assert dialog.save.isEnabled()
    assert dialog.values()["shared_trial"] is True
    assert dialog.values()["plan"] == "Dùng thử chung · 7 ngày"
    fields = dict(dialog.fields)
    current[0] = "en" if language == "vi" else "vi"
    dialog.retranslate(current[0])
    assert all(dialog.fields[key] is value for key, value in fields.items())
    assert dialog.shared_trial.text() == text("shared_trial")
    assert dialog.values()["end"] and dialog.values()["shared_trial"] is True
    dialog.set_busy(True)
    assert not dialog.shared_trial.isEnabled() and not dialog.save.isEnabled()
    dialog.set_busy(False)
    assert dialog.shared_trial.isEnabled() and not dialog.lifetime.isEnabled()
    dialog.close()
    dialog.deleteLater()
    app.processEvents()


def test_issued_shared_key_cannot_change_type_and_table_translates_unlimited_devices(monkeypatch):
    app = QApplication.instance() or QApplication([])
    monkeypatch.setattr("key_manager.ui.save_settings", lambda *_: None)
    record = RECORD | {"plan": "Dùng thử chung · 31 ngày", "shared_trial": True, "device": ""}
    window = MainWindow(CONNECTION, auto_load=False)
    window.records = [record]
    window._render()
    window.table.selectRow(0)
    window._controls()
    item = window.table.item(0, window.columns.index("device"))
    assert item.text() == window.text("unlimited_devices")
    assert not window.buttons["reset"].isEnabled()
    dialog = RecordDialog(window.text, record, window)
    window._editor = dialog
    assert dialog.shared_trial.isChecked() and not dialog.shared_trial.isEnabled()
    dialog.set_busy(True)
    dialog.set_busy(False)
    assert not dialog.shared_trial.isEnabled()
    window.language_box.setCurrentIndex(1)
    assert window.table.item(0, window.columns.index("device")) is item
    assert item.text() == "Unlimited devices"
    assert dialog.shared_trial.text() == CATALOG["en"]["shared_trial"]
    window._editor = None
    dialog.close()
    window.close()
    dialog.deleteLater()
    window.deleteLater()
    app.processEvents()


@pytest.mark.parametrize("version", [3, 4])
def test_shared_saves_require_v4_and_old_server_never_receives_the_write(version):
    operations = []

    def serve(request):
        params = json.loads(json.loads(request.content)["payload"])
        operations.append(params["operation"])
        if params["operation"] == "list":
            return response(
                request, {"records": [], "total": 0, "offset": 0, "admin_api_version": version}
            )
        assert params["fields"]["shared_trial"] is True
        return response(request, {"shared_trial": True})

    client = AdminClient(CONNECTION, httpx.MockTransport(serve))
    if version == 3:
        with pytest.raises(AdminError, match="upgrade"):
            client.call("create", key=RECORD["key"], fields={"shared_trial": True})
        assert operations == ["list"]
    else:
        assert (
            client.call("create", key=RECORD["key"], fields={"shared_trial": True})["shared_trial"]
            is True
        )
        assert operations == ["list", "create"]


def test_paid_editor_defaults_to_single_device_and_keeps_existing_dates():
    app = QApplication.instance() or QApplication([])

    def text(key, **params):
        return CATALOG["vi"][key].format(**params)

    dialog = RecordDialog(text, RECORD)
    assert not dialog.shared_trial.isChecked()
    assert dialog.values()["shared_trial"] is False
    assert dialog.fields["start"].date() == QDate(2026, 11, 30)
    assert dialog.values()["plan"] == "31 ngày"
    dialog.close()
    dialog.deleteLater()
    app.processEvents()
