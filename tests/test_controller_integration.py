from __future__ import annotations

import os
from collections.abc import Callable
from pathlib import Path
from typing import Any
from unittest.mock import patch

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QEventLoop, QTimer
from PySide6.QtWidgets import QApplication

from calibration_handoff.controllers.workflow_controller import WorkflowController
from calibration_handoff.models.domain import (
    AsyncStatus,
    ConnectResult,
    ConnectionForm,
    ManifestContext,
    PageKey,
    RemoteOption,
    SelectedEntry,
    SelectedEntryKind,
    SubmitType,
    TaskOption,
    UploadResult,
)
from calibration_handoff.services.settings_store import SavedSettings, SettingsStore
from calibration_handoff.services import upload_check


class FakeFtpService:
    def __init__(self) -> None:
        self.upload_arguments: tuple[Any, ...] | None = None

    def connect(self, form: ConnectionForm) -> ConnectResult:
        return ConnectResult((), "")

    def upload(
        self,
        username: str,
        entity: str,
        step: str,
        upload_files: tuple[SelectedEntry, ...],
        previews: tuple[SelectedEntry, ...],
        manifest: ManifestContext,
        *,
        upload_plan=None,
    ) -> UploadResult:
        self.upload_arguments = (
            username,
            entity,
            step,
            upload_files,
            previews,
            manifest,
        )
        return UploadResult(f"/{username}/{entity}/{step}", ("one", "two"))

    def disconnect(self) -> None:
        pass


class FakeCatalogApi:
    def connect(self, form: ConnectionForm) -> ConnectResult:
        return ConnectResult((RemoteOption("Project", "Project"),), "")

    def list_entities(self, project: str) -> tuple[RemoteOption, ...]:
        return (RemoteOption("Entity", "Entity"),)

    def list_tasks(
        self,
        project: str,
        entity: str,
    ) -> tuple[TaskOption, ...]:
        return (
            TaskOption(
                "Task",
                "Task",
                step="",
                step_source="api",
            ),
        )

    def get_task_step(
        self,
        project: str,
        entity: str,
        task_name: str,
    ) -> str:
        return "lighting"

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


@pytest.mark.parametrize("passed", [None, ""])
def test_controller_wires_the_entire_workflow(tmp_path: Path, caplog, passed) -> None:
    app = QApplication.instance() or QApplication([])
    service = FakeFtpService()
    settings_store = SettingsStore(tmp_path / "calibration_handoff.ini")
    settings_store.save(
        SavedSettings(
            connection_form=ConnectionForm(
                host="ftp.example.com",
                port="21",
                username="tester",
                password="secret",
            ),
            project="Project",
            entity="Entity",
            task="Task",
            submit_type=SubmitType.PUBLISH,
            comment="Saved comment",
            publish_options={"quality": "high"},
        )
    )
    controller = WorkflowController(service, FakeCatalogApi(), settings_store)
    assert controller.state.connection_form.host == "ftp.example.com"
    assert controller.state.comment == "Saved comment"
    assert controller.state.publish_options == {}
    assert settings_store.load().publish_options == {}
    assert "publish_options_json = {}" in settings_store.path.read_text(encoding="utf-8")

    _wait_for(
        controller,
        lambda: controller.state.step_status is AsyncStatus.SUCCESS,
        controller.connect_ftp,
    )
    assert controller.state.active_page is PageKey.METADATA
    assert controller.state.project is not None
    assert controller.state.project.name == "Project"
    assert controller.state.entity is not None
    assert controller.state.entity.name == "Entity"
    assert controller.state.task is not None
    assert controller.state.task.name == "Task"
    assert controller.state.submit_type is SubmitType.PUBLISH
    controller.go_to_publish()
    assert controller.state.active_page is PageKey.PUBLISH

    asset = tmp_path / "asset.txt"
    preview = tmp_path / "preview.mp4"
    asset.touch()
    preview.touch()
    controller.add_upload_files(
        (SelectedEntry(str(asset), asset.name, SelectedEntryKind.FILE),)
    )
    controller.add_previews(
        (SelectedEntry(str(preview), preview.name, SelectedEntryKind.FILE),)
    )
    controller.set_comment("短")
    with patch("calibration_handoff.controllers.workflow_controller.build_upload_plan") as scan:
        _wait_for(controller, lambda: controller.state.submission_status is AsyncStatus.ERROR,
                  controller.submit)
        scan.assert_not_called()
    assert "备注" in controller.state.submission_error
    controller.set_comment("Ready")
    stages = []
    controller.state_changed.connect(
        lambda state: stages.append(state.submission_stage)
        if state.submission_status is AsyncStatus.LOADING else None
    )
    warnings = []
    controller.upload_check_failed.connect(warnings.append)
    reason = "文件名不符合要求\n<asset.txt>"
    with patch.object(
        upload_check, "check_before_upload",
        side_effect=[reason, RuntimeError("broken check"), passed],
    ) as check:
        for count in (1, 2):
            _wait_for(
                controller,
                lambda: controller.state.submission_status is AsyncStatus.ERROR,
                controller.submit,
            )
            app.processEvents()
            assert len(warnings) == count
            assert controller.state.submission_error == warnings[-1]
            assert service.upload_arguments is None
        assert warnings[0] == reason
        assert "app.log" in warnings[1]
        assert "Traceback" in caplog.text
        assert "RuntimeError: broken check" in caplog.text
        assert check.call_args.args[0]["upload_files"] == [str(asset)]
        _wait_for(
            controller,
            lambda: controller.state.submission_status is AsyncStatus.SUCCESS,
            controller.submit,
        )
        assert len(warnings) == 2
        assert stages[-4:] == ["正在检查…", "正在扫描文件…", "正在核对文件…", "正在上传…"]

    assert controller.last_submission_dictionary is not None
    assert controller.last_submission_dictionary["step"] == "lighting"
    assert controller.last_submission_dictionary["submit_type"] == "publish"
    assert service.upload_arguments is not None
    assert service.upload_arguments[:3] == ("tester", "Entity", "lighting")
    assert controller.state.result_directory == "/tester/Entity/lighting"
    controller.shutdown()
    app.processEvents()
