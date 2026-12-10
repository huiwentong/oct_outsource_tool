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
