from __future__ import annotations

import faulthandler
import logging
import os
import sys
import tempfile
import threading
import traceback
from pathlib import Path

from calibration_handoff import __version__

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


def _resource_path(*parts: str) -> Path:
    return Path(__file__).resolve().parent.joinpath("resources", *parts)


class _Tee:
    def __init__(self, console, stream):
        self.console = console
        self.stream = stream
        self.line_start = True
        self.lock = threading.RLock()

    def write(self, text: str) -> int:
        with self.lock:
            for line in text.splitlines(keepends=True):
                prefix = f"[v{__version__}] " if self.line_start else ""
                self.stream.write(prefix + line)
                self.line_start = line.endswith(("\n", "\r"))
            self.stream.flush()
            if self.console is not None:
                self.console.write(text)
        return len(text)

    def flush(self) -> None:
        self.stream.flush()
        if self.console is not None:
            self.console.flush()

    def __getattr__(self, name):
        return getattr(self.console if self.console is not None else self.stream, name)


def _configure_logging() -> Path:
    if getattr(sys, "frozen", False):
        log_directory = Path(sys.executable).resolve().parent
    else:
        log_directory = Path(__file__).resolve().parents[2]
    log_path = log_directory / "app.log"
    try:
        stream = log_path.open("a", encoding="utf-8", errors="backslashreplace", buffering=1)
    except OSError:
        log_path = Path(tempfile.gettempdir()) / "CalibrationHandoff" / "app.log"
        log_path.parent.mkdir(parents=True, exist_ok=True)
        stream = log_path.open("a", encoding="utf-8", errors="backslashreplace", buffering=1)

    # PyInstaller windowed builds have no console streams.
    sys.stdout = _Tee(sys.stdout, stream)
    sys.stderr = _Tee(sys.stderr, stream)
    logging.basicConfig(
        stream=stream,
        level=logging.DEBUG,
        format=f"%(asctime)s [v{__version__}] %(levelname)s [%(threadName)s] %(name)s %(filename)s:%(lineno)d %(message)s",
        force=True,
    )
    faulthandler.enable(file=stream)
    logging.info("Application started (pid=%s, log=%s)", os.getpid(), log_path)
    if log_path.parent != log_directory:
        logging.warning("Cannot write app.log in %s", log_directory)
    return log_path


def _install_exception_hook(log_path: Path) -> None:
    from PySide6.QtWidgets import QApplication, QMessageBox

    def handle_exception(exc_type, exc_value, exc_traceback) -> None:
        logging.error(
            "Unhandled exception",
            exc_info=(exc_type, exc_value, exc_traceback),
        )
        if threading.current_thread() is not threading.main_thread() or not QApplication.instance():
            return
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
    log_path = _configure_logging()

    def thread_error(args):
        logging.error(
            "Unhandled thread exception",
            exc_info=(args.exc_type, args.exc_value, args.exc_traceback),
        )

    threading.excepthook = thread_error
    try:
        return _run_application(log_path)
    except Exception:
        logging.exception("Application failed")
        return 1


def _run_application(log_path: Path) -> int:
    _prepare_frozen_qt_runtime()
    from PySide6.QtCore import Qt, QtMsgType, qInstallMessageHandler

    levels = {
        QtMsgType.QtDebugMsg: logging.DEBUG,
        QtMsgType.QtInfoMsg: logging.INFO,
        QtMsgType.QtWarningMsg: logging.WARNING,
        QtMsgType.QtCriticalMsg: logging.ERROR,
        QtMsgType.QtFatalMsg: logging.CRITICAL,
    }

    def qt_message(kind, context, message):
        logging.getLogger("Qt").log(levels.get(kind, logging.INFO), "%s: %s", context.category, message)

    qInstallMessageHandler(qt_message)
    from PySide6.QtGui import QIcon
    from PySide6.QtWidgets import QApplication
    from calibration_handoff.views.main_window import MainWindow
    from calibration_handoff.views.theme import STYLESHEET

    QApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )
    app = QApplication(sys.argv)
    _install_exception_hook(log_path)
    app.setApplicationName("Calibration Handoff")
    app.setApplicationVersion(__version__)
    app.setOrganizationName("Calibration Tools")
    app.setStyle("Fusion")
    app.setStyleSheet(STYLESHEET)

    icon_path = _resource_path("app.ico")
    if icon_path.exists():
        app.setWindowIcon(QIcon(str(icon_path)))

    window = MainWindow()
    window.show()
    exit_code = app.exec()
    logging.info("Application exited (code=%s)", exit_code)
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
