from __future__ import annotations

import os
from collections.abc import Callable
from typing import Any

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QEventLoop, QTimer
from PySide6.QtWidgets import QApplication

from calibration_handoff.controllers.workflow_controller import WorkflowController
from calibration_handoff.models.domain import (
    AsyncStatus,
    ConnectResult,
    ConnectionForm,
    PageKey,
    RemoteOption,
    SelectedEntry,
    SelectedEntryKind,
    SubmitType,
    TaskOption,
    UploadResult,
)


class FakeFtpService:
    def __init__(self) -> None:
        self.upload_arguments: tuple[Any, ...] | None = None

    def connect(self, form: ConnectionForm) -> ConnectResult:
        return ConnectResult((RemoteOption("Project", "/Project"),), "/")

    def list_entities(self, project_path: str) -> tuple[RemoteOption, ...]:
        return (RemoteOption("Entity", f"{project_path}/Entity"),)

    def list_tasks(
        self,
        project_path: str,
        entity_path: str,
    ) -> tuple[TaskOption, ...]:
        return (
            TaskOption(
                "Task",
                f"{entity_path}/Task",
                step="lighting",
                step_source="manifest",
            ),
        )

    def upload(
        self,
        username: str,
        entity: str,
        step: str,
        upload_files: tuple[SelectedEntry, ...],
        previews: tuple[SelectedEntry, ...],
    ) -> UploadResult:
        self.upload_arguments = (
            username,
            entity,
            step,
            upload_files,
            previews,
        )
        return UploadResult(f"/{username}/{entity}/{step}", ("one", "two"))

    def disconnect(self) -> None:
        pass


def _wait_for(
    controller: WorkflowController,
    predicate: Callable[[], bool],
    action: Callable[[], None] | None = None,
) -> None:
    loop = QEventLoop()

    def evaluate(_state: object) -> None:
        if predicate():
            loop.quit()

    controller.state_changed.connect(evaluate)
    if action:
        action()
    if predicate():
        loop.quit()
    QTimer.singleShot(3000, loop.quit)
    loop.exec()
    controller.state_changed.disconnect(evaluate)
    assert predicate(), "workflow did not reach expected state"


def test_controller_wires_the_entire_workflow() -> None:
    app = QApplication.instance() or QApplication([])
    service = FakeFtpService()
    controller = WorkflowController(service)

    for field, value in (
        ("host", "ftp.example.com"),
        ("port", "21"),
        ("username", "tester"),
        ("password", "secret"),
    ):
        controller.set_connection_field(field, value)

    _wait_for(
        controller,
        lambda: controller.state.active_page is PageKey.METADATA,
        controller.connect_ftp,
    )
    project = controller.state.projects[0]
    _wait_for(
        controller,
        lambda: controller.state.entities_status is AsyncStatus.SUCCESS,
        lambda: controller.set_project(project),
    )
    entity = controller.state.entities[0]
    _wait_for(
        controller,
        lambda: controller.state.tasks_status is AsyncStatus.SUCCESS,
        lambda: controller.set_entity(entity),
    )
    task = controller.state.tasks[0]
    controller.set_task(task)
    controller.set_submit_type(SubmitType.PUBLISH)
    controller.go_to_publish()
    assert controller.state.active_page is PageKey.PUBLISH

    controller.set_comment("Ready")
    controller.add_upload_files(
        (SelectedEntry("C:/asset.txt", "asset.txt", SelectedEntryKind.FILE),)
    )
    controller.add_previews(
        (SelectedEntry("C:/preview.mp4", "preview.mp4", SelectedEntryKind.FILE),)
    )
    _wait_for(
        controller,
        lambda: controller.state.submission_status is AsyncStatus.SUCCESS,
        controller.submit,
    )

    assert controller.last_submission_dictionary is not None
    assert controller.last_submission_dictionary["step"] == "lighting"
    assert controller.last_submission_dictionary["submit_type"] == "publish"
    assert service.upload_arguments is not None
    assert service.upload_arguments[:3] == ("tester", "Entity", "lighting")
    assert controller.state.result_directory == "/tester/Entity/lighting"
    controller.shutdown()
    app.processEvents()
