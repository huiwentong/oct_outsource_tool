from __future__ import annotations

from calibration_handoff.models.domain import (
    ConnectionForm,
    RemoteOption,
    SelectedEntry,
    SelectedEntryKind,
    SubmitType,
    TaskOption,
)
from calibration_handoff.models.workflow import (
    WorkflowState,
    build_submission_dictionary,
    metadata_complete,
    validate_connection,
    validate_content,
)


def _complete_state() -> WorkflowState:
    return WorkflowState(
        connection_form=ConnectionForm(
            host="ftp.example.com",
            port="21",
            username="outsourcer",
            password="secret",
        ),
        project=RemoteOption("Project A", "/Project A"),
        entity=RemoteOption("Hero", "/Project A/Hero"),
        task=TaskOption(
            "Task 01",
            "/Project A/Hero/Task 01",
            step="animation",
            step_source="api",
        ),
        submit_type=SubmitType.DAILY,
        comment="First calibration delivery",
        upload_files=(
            SelectedEntry("C:/work/a.txt", "a.txt", SelectedEntryKind.FILE),
        ),
        previews=(
            SelectedEntry("C:/work/preview.mp4", "preview.mp4", SelectedEntryKind.FILE),
        ),
        publish_options={"color": "rec709"},
    )


def test_connection_validation() -> None:
    assert validate_connection(ConnectionForm()) == "请填写 FTP 地址"
    assert (
        validate_connection(
            ConnectionForm(host="host", port="70000", username="user", password="pw")
        )
        == "端口必须是 1 - 65535 之间的整数"
    )
    assert (
        validate_connection(
            ConnectionForm(
                host="host",
                port="21",
                username="user",
                password="pw",
            )
        )
        is None
    )


def test_metadata_and_content_validation() -> None:
    state = _complete_state()
    assert metadata_complete(state)
    assert validate_content(state) is None

    state.comment = ""
    assert validate_content(state) == "请填写 Comment"
    state.comment = "ok"
    state.previews = ()
    assert validate_content(state) == "请至少选择一个 preview 文件"


def test_daily_allows_empty_upload_files_but_publish_does_not() -> None:
    state = _complete_state()
    state.upload_files = ()
    state.submit_type = SubmitType.DAILY
    assert validate_content(state) is None

    state.submit_type = SubmitType.PUBLISH
    assert validate_content(state) == "请至少选择一个 upload file 或文件夹"


def test_submission_dictionary_captures_all_fields() -> None:
    payload = build_submission_dictionary(_complete_state())

    assert payload == {
        "ftp": {
            "host": "ftp.example.com",
            "port": 21,
            "username": "outsourcer",
            "password": "secret",
        },
        "project": "Project A",
        "entity": "Hero",
        "task_name": "Task 01",
        "submit_type": "daily",
        "step": "animation",
        "comment": "First calibration delivery",
        "upload_files": ["C:/work/a.txt"],
        "previews": ["C:/work/preview.mp4"],
        "publish_options": {"color": "rec709"},
    }
