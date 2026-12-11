from __future__ import annotations

import logging
import os
import sys
import traceback
from pathlib import Path

_QT_DLL_DIRECTORIES: list[object] = []


def _prepare_frozen_qt_runtime() -> None:
    if sys.platform != "win32" or not getattr(sys, "frozen", False):
        return
    bundle_root = Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent))
    search_paths = [
        bundle_root / "PySide6",
        bundle_root / "shiboken6",
    ]
    current_path = os.environ.get("PATH", "")
    for directory in reversed(search_paths):
        if not directory.is_dir():
            continue
        _QT_DLL_DIRECTORIES.append(os.add_dll_directory(str(directory)))
        os.environ["PATH"] = f"{directory}{os.pathsep}{current_path}"


_prepare_frozen_qt_runtime()

from PySide6.QtCore import Qt
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication, QMessageBox

from calibration_handoff.views.main_window import MainWindow
from calibration_handoff.views.theme import STYLESHEET


def _resource_path(*parts: str) -> Path:
    return Path(__file__).resolve().parent.joinpath("resources", *parts)


def _configure_logging() -> Path:
    local_app_data = Path(
        os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local")
    )
    log_directory = local_app_data / "CalibrationHandoff"
    log_directory.mkdir(parents=True, exist_ok=True)
    log_path = log_directory / "app.log"
    logging.basicConfig(
        filename=log_path,
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
        encoding="utf-8",
    )
    return log_path


def _install_exception_hook(log_path: Path) -> None:
    def handle_exception(exc_type, exc_value, exc_traceback) -> None:
        logging.error(
            "Unhandled exception",
            exc_info=(exc_type, exc_value, exc_traceback),
        )
        details = "".join(traceback.format_exception(exc_type, exc_value, exc_traceback))
        message = QMessageBox()
        message.setIcon(QMessageBox.Icon.Critical)
        message.setWindowTitle("Calibration Handoff")
        message.setText("应用遇到未处理错误。")
        message.setInformativeText(f"诊断日志：{log_path}")
        message.setDetailedText(details)
        message.exec()

    sys.excepthook = handle_exception


def main() -> int:
    QApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )
    app = QApplication(sys.argv)
    app.setApplicationName("Calibration Handoff")
    app.setOrganizationName("Calibration Tools")
    app.setStyle("Fusion")
    app.setStyleSheet(STYLESHEET)

    icon_path = _resource_path("app.ico")
    if icon_path.exists():
        app.setWindowIcon(QIcon(str(icon_path)))

    log_path = _configure_logging()
    _install_exception_hook(log_path)
    logging.info("Application started")

    window = MainWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
