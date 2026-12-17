from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QMessageBox

from calibration_handoff.services.settings_store import SettingsStore
from calibration_handoff.views.main_window import MainWindow


def test_main_window_constructs(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(SettingsStore, "default_path", staticmethod(lambda: tmp_path / "test.ini"))
    app = QApplication.instance() or QApplication([])
    window = MainWindow()
    assert window.stack.count() == 3
    assert window.stack.currentIndex() == 0
    dialogs = []
    monkeypatch.setattr(QMessageBox, "exec", lambda dialog: dialogs.append(dialog))
    reason = "<asset.txt>\n文件名有误"
    window.controller.upload_check_failed.emit(reason)
    assert len(dialogs) == 1
    assert dialogs[0].textFormat() == Qt.TextFormat.PlainText
    assert dialogs[0].text() == reason
    window.close()
    app.processEvents()
