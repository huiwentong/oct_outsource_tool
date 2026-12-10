from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

from calibration_handoff.views.main_window import MainWindow


def test_main_window_constructs() -> None:
    app = QApplication.instance() or QApplication([])
    window = MainWindow()
    assert window.stack.count() == 3
    assert window.stack.currentIndex() == 0
    window.close()
    app.processEvents()
