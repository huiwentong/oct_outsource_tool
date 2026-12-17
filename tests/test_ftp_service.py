from __future__ import annotations

import json
import threading
from collections.abc import Iterator
from pathlib import Path

import pytest
from pyftpdlib.authorizers import DummyAuthorizer
from pyftpdlib.handlers import FTPHandler
from pyftpdlib.servers import FTPServer

from calibration_handoff.models.domain import (
    ConnectionForm,
    ManifestContext,
    SelectedEntry,
    SelectedEntryKind,
)
from calibration_handoff.services.ftp_service import FtpService


@pytest.fixture()
def ftp_server(tmp_path: Path) -> Iterator[tuple[str, int, Path]]:
    remote_root = tmp_path / "remote"
    task_directory = remote_root / "Project A" / "Hero" / "Task 01"
    task_directory.mkdir(parents=True)
    (task_directory / "_task.json").write_text(
        json.dumps({"step": "animation"}),
        encoding="utf-8",
    )

    authorizer = DummyAuthorizer()
    authorizer.add_user("tester", "secret", str(remote_root), perm="elradfmwMT")
    handler = FTPHandler
    handler.authorizer = authorizer
    handler.passive_ports = range(61000, 61020)
    server = FTPServer(("127.0.0.1", 0), handler)
    port = server.socket.getsockname()[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()

    try:
        yield "127.0.0.1", port, remote_root
    finally:
        server.close_all()
        thread.join(timeout=3)


def test_catalog_discovery_and_upload(
    ftp_server: tuple[str, int, Path],
    tmp_path: Path,
) -> None:
    host, port, remote_root = ftp_server
    service = FtpService(timeout=5)
    connection = service.connect(
        ConnectionForm(host=host, port=str(port), username="tester", password="secret")
    )

    assert [project.name for project in connection.projects] == ["Project A"]
    project = connection.projects[0]
    entities = service.list_entities(project.path)
    assert [entity.name for entity in entities] == ["Hero"]

    tasks = service.list_tasks(project.path, entities[0].path)
    assert len(tasks) == 1
    assert tasks[0].name == "Task 01"
    assert tasks[0].step == "animation"
    assert tasks[0].step_source == "manifest"

    local_root = tmp_path / "local"
    folder = local_root / "Textures"
    folder.mkdir(parents=True)
    (local_root / "asset.txt").write_text("asset", encoding="utf-8")
    (folder / "albedo.exr").write_bytes(b"exr")
    preview = local_root / "preview.mp4"
    preview.write_bytes(b"preview")

    result = service.upload(
        username="tester",
        entity=entities[0].name,
        step=tasks[0].step,
        upload_files=(
            SelectedEntry(
                str(local_root / "asset.txt"),
                "asset.txt",
                SelectedEntryKind.FILE,
            ),
            SelectedEntry(
                str(folder),
                "Textures",
                SelectedEntryKind.DIRECTORY,
            ),
        ),
        previews=(
            SelectedEntry(str(preview), "preview.mp4", SelectedEntryKind.FILE),
        ),
        manifest=ManifestContext(
            project="Project A",
            entity_name="Hero",
            task_step="animation",
            task_name="Task 01",
            comment="Calibration upload",
            publish_options={"ma_file": "asset.txt"},
        ),
    )

    assert result.remote_directory == "/tester/Hero/animation"
    assert len(result.files) == 4
    assert result.manifest_path == "/tester/Hero/animation/Task 01_manifest.json"
    target = remote_root / "tester" / "Hero" / "animation"
    assert (target / "asset.txt").read_text(encoding="utf-8") == "asset"
    assert (target / "Textures" / "albedo.exr").read_bytes() == b"exr"
    assert (target / "preview.mp4").read_bytes() == b"preview"
    manifest = json.loads(
        (target / "Task 01_manifest.json").read_text(encoding="utf-8")
    )
    assert manifest == {
        "upload_files": ["asset.txt", "Textures/albedo.exr"],
        "publish_options": {"ma_file": "asset.txt"},
        "previews": ["preview.mp4"],
        "entity_name": "Hero",
        "type": "asset",
        "task_step": "animation",
        "task_name": "Task 01",
        "project": "Project A",
        "comment": "Calibration upload",
    }
    service.disconnect()


def test_publish_options_follow_actual_upload_names(ftp_server, tmp_path):
    from calibration_handoff.services.ftp_service import build_upload_plan
    from calibration_handoff.services.upload_check import check_publish_files

    host, port, remote = ftp_server
    first = tmp_path / "a" / "hero.ma"
    second = tmp_path / "b" / "hero.ma"
    texture = tmp_path / "Textures" / "color.exr"
    for path in (first, second, texture):
        path.parent.mkdir()
        path.write_text(path.parent.name)
    entries = (
        SelectedEntry(str(first), first.name, SelectedEntryKind.FILE),
        SelectedEntry(str(second), second.name, SelectedEntryKind.FILE),
        SelectedEntry(str(texture.parent), "Textures", SelectedEntryKind.DIRECTORY),
    )
    plan = build_upload_plan(entries, ())
    data = dict(step="tex", submit_type="publish", comment="ready",
                upload_files=[entry.path for entry in entries],
                publish_options={"ma_file": str(second), "src_tex_files": [str(texture)],
                                 "turntable_frame_step": 4})
    assert check_publish_files(data, upload_plan=plan) is None
    assert data["publish_options"]["ma_file"] == "hero (1).ma"
    service = FtpService(timeout=5)
    service.connect(ConnectionForm(host, str(port), "tester", "secret"))
    try:
        service.upload("tester", "Hero", "tex", entries, (),
                       ManifestContext("Project", "Hero", "tex", "Texture", "ready",
                                       data["publish_options"]), upload_plan=plan)
    finally:
        service.disconnect()
    target = remote / "tester" / "Hero" / "tex"
    manifest = json.loads((target / "Texture_manifest.json").read_text(encoding="utf-8"))
    assert manifest["upload_files"] == ["hero.ma", "hero (1).ma", "Textures/color.exr"]
    assert manifest["publish_options"] == {
        "ma_file": "hero (1).ma", "src_tex_files": ["Textures/color.exr"],
        "turntable_frame_step": 4,
    }
    assert (target / "hero (1).ma").read_text() == "b"


def test_rejects_non_video_preview(tmp_path: Path) -> None:
    from calibration_handoff.services.ftp_service import collect_local_uploads

    preview = tmp_path / "preview.avi"
    preview.write_bytes(b"not supported")
    with pytest.raises(Exception, match="MOV / MP4"):
        collect_local_uploads(
            (),
            (SelectedEntry(str(preview), preview.name, SelectedEntryKind.FILE),),
        )


def test_daily_manifest_has_empty_upload_files_and_publish_options(
    ftp_server: tuple[str, int, Path],
    tmp_path: Path,
) -> None:
    host, port, remote_root = ftp_server
    service = FtpService(timeout=5)
    service.connect(
        ConnectionForm(host=host, port=str(port), username="tester", password="secret")
    )
    preview = tmp_path / "daily.mp4"
    preview.write_bytes(b"daily preview")

    result = service.upload(
        username="tester",
        entity="Hero",
        step="animation",
        upload_files=(),
        previews=(
            SelectedEntry(str(preview), preview.name, SelectedEntryKind.FILE),
        ),
        manifest=ManifestContext(
            project="Project A",
            entity_name="Hero",
            task_step="animation",
            task_name="daily",
            comment="Daily delivery",
            publish_options={},
        ),
    )

    manifest = json.loads(
        (remote_root / result.manifest_path.lstrip("/")).read_text(encoding="utf-8")
    )
    assert manifest["upload_files"] == []
    assert manifest["publish_options"] == {}
    assert manifest["previews"] == ["daily.mp4"]
    service.disconnect()
