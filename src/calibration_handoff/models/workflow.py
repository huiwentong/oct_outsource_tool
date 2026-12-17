from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from calibration_handoff.models.domain import (
    AsyncStatus,
    ConnectionForm,
    PageKey,
    RemoteOption,
    SelectedEntry,
    SubmitType,
    TaskOption,
)


@dataclass(slots=True)
class WorkflowState:
    active_page: PageKey = PageKey.CONNECTION
    connection_form: ConnectionForm = field(default_factory=ConnectionForm)
    connection_status: AsyncStatus = AsyncStatus.IDLE
    connection_error: str = ""
    projects: tuple[RemoteOption, ...] = ()

    entities_status: AsyncStatus = AsyncStatus.IDLE
    entities_error: str = ""
    entities: tuple[RemoteOption, ...] = ()

    tasks_status: AsyncStatus = AsyncStatus.IDLE
    tasks_error: str = ""
    tasks: tuple[TaskOption, ...] = ()
    step_status: AsyncStatus = AsyncStatus.IDLE
    step_error: str = ""

    project: RemoteOption | None = None
    entity: RemoteOption | None = None
    task: TaskOption | None = None
    submit_type: SubmitType | None = None

    comment: str = ""
    upload_files: tuple[SelectedEntry, ...] = ()
    previews: tuple[SelectedEntry, ...] = ()
    publish_options: dict[str, Any] = field(default_factory=dict)

    submission_status: AsyncStatus = AsyncStatus.IDLE
    submission_stage: str = ""
    submission_error: str = ""
    result_directory: str | None = None
    uploaded_file_count: int = 0
    connection_confirmed: bool = False


def validate_connection(form: ConnectionForm) -> str | None:
    if not form.host.strip():
        return "请填写 FTP 地址"
    if not form.port.strip().isdigit():
        return "端口必须是 1 - 65535 之间的整数"
    port = int(form.port)
    if not 1 <= port <= 65535:
        return "端口必须是 1 - 65535 之间的整数"
    if not form.username.strip():
        return "请填写用户名"
    if not form.password:
        return "请填写密码"
    return None


def validate_metadata(state: WorkflowState) -> str | None:
    if state.project is None:
        return "请选择 Project"
    if state.entity is None:
        return "请选择 Entity"
    if state.task is None:
        return "请选择 Task name"
    if not state.task.step.strip():
        return "正在识别任务 Step"
    if state.submit_type is None:
        return "请选择 Submit type"
    return None


def metadata_complete(state: WorkflowState) -> bool:
    return validate_metadata(state) is None


def validate_content(state: WorkflowState) -> str | None:
    if not state.comment.strip():
        return "请填写 Comment"
    if state.submit_type is SubmitType.PUBLISH and not state.upload_files:
        return "请至少选择一个 upload file 或文件夹"
    if not state.previews:
        return "请至少选择一个 preview 文件"
    return None


def build_submission_dictionary(state: WorkflowState) -> dict[str, Any]:
    """Capture every entered field in the required submission shape."""
    metadata_error = validate_metadata(state)
    if metadata_error:
        raise ValueError(metadata_error)

    assert state.project is not None
    assert state.entity is not None
    assert state.task is not None
    assert state.submit_type is not None

    return {
        "ftp": {
            "host": state.connection_form.host.strip(),
            "port": int(state.connection_form.port),
            "username": state.connection_form.username.strip(),
            "password": state.connection_form.password,
        },
        "project": state.project.name,
        "entity": state.entity.name,
        "task_name": state.task.name,
        "submit_type": state.submit_type.value,
        "step": state.task.step,
        "comment": state.comment.strip(),
        "upload_files": [entry.path for entry in state.upload_files],
        "previews": [entry.path for entry in state.previews],
        "publish_options": dict(state.publish_options),
    }
