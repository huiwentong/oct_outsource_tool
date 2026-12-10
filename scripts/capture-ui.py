from __future__ import annotations

import os
from dataclasses import replace
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

from calibration_handoff.models.domain import (
    AsyncStatus,
    ConnectionForm,
    PageKey,
    RemoteOption,
    SelectedEntry,
    SelectedEntryKind,
    SubmitType,
    TaskOption,
)
from calibration_handoff.models.workflow import WorkflowState
from calibration_handoff.views.main_window import MainWindow
from calibration_handoff.views.theme import STYLESHEET


def main() -> None:
    root = Path(__file__).resolve().parents[1]
    output = root / "screenshots"
    output.mkdir(exist_ok=True)

    app = QApplication([])
    app.setStyle("Fusion")
    app.setStyleSheet(STYLESHEET)
    window = MainWindow()
    window.resize(1120, 840)
    window.show()
    app.processEvents()
    window.grab().save(str(output / "01-connection.png"))

    project = RemoteOption("Project A", "/Project A")
    entity = RemoteOption("Hero", "/Project A/Hero")
    task = TaskOption(
        "Task 01",
        "/Project A/Hero/Task 01",
        step="animation",
        step_source="api",
    )
    base = WorkflowState(
        connection_form=ConnectionForm(
            host="ftp.example.com",
            port="21",
            username="tester",
            password="secret",
        ),
        connection_status=AsyncStatus.SUCCESS,
        connection_confirmed=True,
        projects=(project,),
        entities_status=AsyncStatus.SUCCESS,
        entities=(entity,),
        tasks_status=AsyncStatus.SUCCESS,
        step_status=AsyncStatus.SUCCESS,
        tasks=(task,),
        project=project,
        entity=entity,
        task=task,
        submit_type=SubmitType.DAILY,
    )
    metadata = replace(base, active_page=PageKey.METADATA)
    window.render_state(metadata)
    app.processEvents()
    window.grab().save(str(output / "02-metadata.png"))

    publish = replace(
        base,
        active_page=PageKey.PUBLISH,
        comment="First calibration delivery.",
        upload_files=(
            SelectedEntry(
                "C:/work/asset.txt",
                "asset.txt",
                SelectedEntryKind.FILE,
            ),
            SelectedEntry(
                "C:/work/Textures",
                "Textures",
                SelectedEntryKind.DIRECTORY,
            ),
        ),
        previews=(
            SelectedEntry(
                "C:/work/preview.mp4",
                "preview.mp4",
                SelectedEntryKind.FILE,
            ),
        ),
    )
    window.render_state(publish)
    app.processEvents()
    window.grab().save(str(output / "03-publish.png"))
    window.close()


if __name__ == "__main__":
    main()
