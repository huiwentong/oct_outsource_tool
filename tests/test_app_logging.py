import os
import subprocess
import sys
from pathlib import Path

from calibration_handoff import __version__


def test_windowed_logging(tmp_path: Path) -> None:
    # Isolate process-wide streams, exception hooks and the Qt event loop.
    program = """
import logging, sys, threading
from pathlib import Path
from calibration_handoff import app
from calibration_handoff.controllers.workflow_controller import AsyncWorker
from calibration_handoff.views import main_window
from PySide6.QtCore import QTimer, qWarning
from PySide6.QtWidgets import QApplication

sys.frozen = True
sys.executable = str(Path.cwd() / 'bin' / 'example.exe')
sys.stdout = sys.stderr = None

def fail():
    raise RuntimeError('thread failure')

class Window:
    def show(self):
        print('中文调试')
        print('stderr output', file=sys.stderr)
        logging.debug('debug output')
        qWarning('qt warning')
        worker = threading.Thread(target=fail)
        worker.start()
        worker.join()
        AsyncWorker(lambda: 1 / 0).run()
        QTimer.singleShot(0, QApplication.quit)

main_window.MainWindow = Window
sys.exit(app.main())
"""
    folder = tmp_path / "bin"
    folder.mkdir()
    path = folder / "app.log"
    path.write_text("previous session\n", encoding="utf-8")
    env = dict(os.environ, PYTHONPATH=str(Path(__file__).resolve().parents[1] / "src"),
               QT_QPA_PLATFORM="offscreen")
    subprocess.run([sys.executable, "-c", program], cwd=tmp_path, env=env, check=True, timeout=30)
    log = path.read_text(encoding="utf-8")
    for message in ("Application started", "中文调试", "stderr output", "debug output",
                    "qt warning", "Unhandled thread exception", "Application exited"):
        assert any(f"[v{__version__}]" in line and message in line for line in log.splitlines())
    for expected in (
        "previous session", "中文调试", "stderr output", "debug output", "qt warning",
        "RuntimeError: thread failure", "ZeroDivisionError", "Traceback", "Application exited",
    ):
        assert expected in log
