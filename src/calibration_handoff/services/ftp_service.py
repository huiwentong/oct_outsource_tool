from __future__ import annotations

import ftplib
import io
import json
import logging
import os
import posixpath
import re
import threading
from time import perf_counter
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Any

from calibration_handoff.services.upload_check import resolve_publish_options

from calibration_handoff.models.domain import (
    ConnectResult,
    ConnectionForm,
    ManifestContext,
    RemoteOption,
    SelectedEntry,
    SelectedEntryKind,
    TaskOption,
    UploadResult,
)

IGNORED_DIRECTORIES = frozenset(
    {
        ".git",
        ".svn",
        "$RECYCLE.BIN",
        "System Volume Information",
    }
)
TASK_MANIFESTS = ("_task.json", "task.json")


class FtpServiceError(RuntimeError):
    pass


class _SessionReusingFtpTls(ftplib.FTP_TLS):
    """Explicit FTPS with TLS session reuse required by servers such as vsftpd."""

    def ntransfercmd(
        self,
        cmd: str,
        rest: int | None = None,
    ) -> tuple[Any, int | None]:
        conn, size = ftplib.FTP.ntransfercmd(self, cmd, rest)
        if conn is not None and self._prot_p:
            conn = self.context.wrap_socket(
                conn,
                server_hostname=self.host,
                session=self.sock.session,
            )
        return conn, size


@dataclass(slots=True, frozen=True)
class PlannedUpload:
    local_path: Path
    relative_path: PurePosixPath
    category: str


def _safe_segment(value: str) -> bool:
    return bool(
        value
        and value not in {".", ".."}
        and "/" not in value
        and "\\" not in value
        and "\0" not in value
        and "\r" not in value
        and "\n" not in value
    )


def _normalize_remote_path(value: str) -> str:
    if "\0" in value or "\\" in value:
        raise FtpServiceError("FTP 路径包含无效字符")
    parts = [part.strip() for part in value.split("/") if part.strip()]
    if any(not _safe_segment(part) for part in parts):
        raise FtpServiceError("FTP 路径包含无效目录")
    return "/" + "/".join(parts)


def _remote_join(*parts: str) -> str:
    segments: list[str] = []
    for part in parts:
        segments.extend(segment.strip() for segment in part.split("/") if segment.strip())
    if any(not _safe_segment(segment) for segment in segments):
        raise FtpServiceError("FTP 路径包含无效目录")
    return "/" + "/".join(segments)


def _manifest_step(raw: bytes) -> str | None:
    try:
        payload: Any = json.loads(raw.decode("utf-8-sig"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        logging.debug("Invalid FTP manifest", exc_info=True)
        return None
    if not isinstance(payload, dict):
        return None

    publish = payload.get("publish")
    nested_step = publish.get("step") if isinstance(publish, dict) else None
    value = (
        payload.get("step")
        or payload.get("publishStep")
        or payload.get("publish_step")
        or nested_step
    )
    return value.strip() if isinstance(value, str) and value.strip() else None


def _collect_directory(
    directory: Path,
    relative: PurePosixPath,
    category: str,
    result: list[PlannedUpload],
) -> None:
    # Windows directory enumeration already supplies the file type, including on SMB.
    with os.scandir(directory) as entries:
        children = sorted(entries, key=lambda item: item.name.lower())
    for child in children:
        if child.is_symlink():
            continue
        child_relative = relative / child.name
        if child.is_dir(follow_symlinks=False):
            _collect_directory(Path(child.path), child_relative, category, result)
        elif child.is_file(follow_symlinks=False):
            result.append(PlannedUpload(Path(child.path), child_relative, category))


def collect_local_uploads(
    upload_files: Iterable[SelectedEntry],
    previews: Iterable[SelectedEntry],
) -> list[PlannedUpload]:
    planned: list[PlannedUpload] = []

    for entry in upload_files:
        # Resolve only selected roots, never every file under a network share.
        source = Path(entry.path).resolve()
        if source.is_dir():
            _collect_directory(
                source,
                PurePosixPath(entry.name),
                "upload",
                planned,
            )
        elif source.is_file():
            planned.append(
                PlannedUpload(source, PurePosixPath(entry.name), "upload")
            )
        else:
            raise FtpServiceError(f"无法读取上传路径：{entry.path}")

    for entry in previews:
        source = Path(entry.path)
        if entry.kind is not SelectedEntryKind.FILE or not source.is_file():
            raise FtpServiceError(f"Preview 必须是一个文件：{entry.path}")
        if source.suffix.lower() not in {".mov", ".mp4"}:
            raise FtpServiceError(f"Preview 仅支持 MOV / MP4：{entry.name}")
        planned.append(
            PlannedUpload(source, PurePosixPath(entry.name), "preview")
        )

    if not planned:
        raise FtpServiceError("没有可上传的文件")

    return planned


UploadPlan = list[tuple[PlannedUpload, str]]


def build_upload_plan(
    upload_files: Iterable[SelectedEntry], previews: Iterable[SelectedEntry]
) -> UploadPlan:
    start = perf_counter()
    logging.info("Upload scan started")
    planned = collect_local_uploads(upload_files, previews)
    scanned = perf_counter()
    plan = _avoid_collisions(planned)
    logging.info(
        "Upload scan: %d files including previews, scan %.3fs, naming %.3fs",
        len(plan), scanned - start, perf_counter() - scanned,
    )
    return plan


def _avoid_collisions(planned: Iterable[PlannedUpload]) -> UploadPlan:
    used: set[str] = set()
    output: list[tuple[PlannedUpload, str]] = []
    for item in planned:
        relative = item.relative_path
        key = relative.as_posix().casefold()
        suffix = 1
        while key in used:
            name = relative.name
            extension = "".join(Path(name).suffixes)
            stem = name[: -len(extension)] if extension else name
            relative = relative.with_name(f"{stem} ({suffix}){extension}")
            key = relative.as_posix().casefold()
            suffix += 1
        used.add(key)
        output.append((item, relative.as_posix()))
    return output


def _manifest_filename(task_name: str) -> str:
    safe_name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", task_name).strip(" .")
    if not safe_name:
        safe_name = "task"
    return f"{safe_name}_manifest.json"


class FtpService:
    def __init__(self, timeout: float = 20.0) -> None:
        self._timeout = timeout
        self._ftp: ftplib.FTP | None = None
        self._username = ""
        self._root_path = "/"
        self._lock = threading.RLock()

    @property
    def is_connected(self) -> bool:
        return self._ftp is not None

    def connect(self, form: ConnectionForm) -> ConnectResult:
        with self._lock:
            self.disconnect()
            ftp: ftplib.FTP
            try:
                ftp = self._connect_encrypted(form)
                ftp.set_pasv(True)
                self._ftp = ftp
                self._username = form.username.strip()
                self._root_path = self._current_directory()
                projects = tuple(
                    option
                    for option in self._list_directories(self._root_path)
                    if option.name != self._username
                )
                return ConnectResult(projects, self._root_path)
            except Exception:
                try:
                    ftp.close()
                except OSError:
                    logging.exception("FTP close failed after connection error")
                self._ftp = None
                self._username = ""
                raise

    def _connect_encrypted(self, form: ConnectionForm) -> ftplib.FTP:
        secure = _SessionReusingFtpTls(timeout=self._timeout)
        secure.encoding = "utf-8"
        try:
            secure.connect(form.host.strip(), int(form.port))
            secure.auth()
        except (ftplib.error_perm, ftplib.error_proto):
            logging.debug("FTP TLS negotiation failed, retrying plain FTP", exc_info=True)
            secure.close()
            return self._connect_plain(form)

        try:
            secure.login(form.username.strip(), form.password)
            secure.prot_p()
            return secure
        except Exception:
            secure.close()
            raise

    def _connect_plain(self, form: ConnectionForm) -> ftplib.FTP:
        plain = ftplib.FTP(timeout=self._timeout)
        plain.encoding = "utf-8"
        try:
            plain.connect(form.host.strip(), int(form.port))
            plain.login(form.username.strip(), form.password)
            return plain
        except Exception:
            plain.close()
            raise

    def disconnect(self) -> None:
        with self._lock:
            ftp = self._ftp
            self._ftp = None
            self._username = ""
            if ftp is None:
                return
            try:
                ftp.quit()
            except Exception:
                logging.debug("FTP quit failed", exc_info=True)
                try:
                    ftp.close()
                except OSError:
                    logging.exception("FTP close failed")

    def list_entities(self, project_path: str) -> tuple[RemoteOption, ...]:
        with self._lock:
            return self._list_directories(_normalize_remote_path(project_path))

    def list_tasks(
        self,
        project_path: str,
        entity_path: str,
    ) -> tuple[TaskOption, ...]:
        with self._lock:
            safe_project = _normalize_remote_path(project_path)
            safe_entity = _normalize_remote_path(entity_path)
            if not safe_entity.startswith(f"{safe_project}/"):
                raise FtpServiceError("Entity 路径不属于当前 Project")

            tasks: list[TaskOption] = []
            for option in self._list_directories(safe_entity):
                try:
                    step = self._read_task_step(option.path)
                except Exception:
                    logging.exception("Could not read task step for %s", option.path)
                    step = None
                tasks.append(
                    TaskOption(
                        name=option.name,
                        path=option.path,
                        step=step if step and _safe_segment(step) else option.name,
                        step_source="manifest" if step and _safe_segment(step) else "task_name",
                    )
                )
            return tuple(tasks)

    def upload(
        self,
        username: str,
        entity: str,
        step: str,
        upload_files: Iterable[SelectedEntry],
        previews: Iterable[SelectedEntry],
        manifest: ManifestContext,
        *,
        upload_plan: UploadPlan | None = None,
    ) -> UploadResult:
        with self._lock:
            ftp = self._require_ftp()
            safe_username = username.strip()
            safe_entity = entity.strip()
            safe_step = step.strip()
            if not all(_safe_segment(value) for value in (safe_username, safe_entity, safe_step)):
                raise FtpServiceError("上传目录包含无效字符")

            target_directory = _remote_join("/", safe_username, safe_entity, safe_step)
            if upload_plan is None:
                upload_plan = build_upload_plan(upload_files, previews)
            options = (
                resolve_publish_options(step, manifest.publish_options, upload_plan)
                if manifest.publish_options else {}
            )
            started = perf_counter()
            logging.info("FTP transfer started: %d files", len(upload_plan))
            self._ensure_directory(ftp, target_directory)
            ensured = {target_directory}

            manifest_name = _manifest_filename(manifest.task_name)
            if any(
                relative.casefold() == manifest_name.casefold()
                for _, relative in upload_plan
            ):
                raise FtpServiceError(
                    f"上传内容中存在保留文件名：{manifest_name}"
                )

            uploaded: list[str] = []
            uploaded_assets: list[str] = []
            uploaded_previews: list[str] = []
            for item, relative in upload_plan:
                remote_path = _remote_join(target_directory, relative)
                relative_parent = PurePosixPath(relative).parent
                remote_parent = (
                    target_directory
                    if str(relative_parent) == "."
                    else _remote_join(target_directory, relative_parent.as_posix())
                )
                if remote_parent not in ensured:
                    self._ensure_directory(ftp, remote_parent)
                    ensured.add(remote_parent)
                ftp.cwd(remote_parent)
                try:
                    with item.local_path.open("rb") as handle:
                        ftp.storbinary(
                            f"STOR {PurePosixPath(relative).name}",
                            handle,
                            blocksize=1024 * 1024,
                        )
                finally:
                    ftp.cwd(target_directory)
                uploaded.append(remote_path)
                if item.category == "preview":
                    uploaded_previews.append(relative)
                else:
                    uploaded_assets.append(relative)

            logging.info("FTP files uploaded in %.3fs; writing manifest", perf_counter() - started)
            manifest_payload = {
                "upload_files": uploaded_assets,
                "publish_options": options,
                "previews": uploaded_previews,
                "entity_name": manifest.entity_name,
                "type": manifest.asset_type,
                "task_step": manifest.task_step,
                "task_name": manifest.task_name,
                "project": manifest.project,
                "comment": manifest.comment,
            }
            manifest_bytes = (
                json.dumps(
                    manifest_payload,
                    ensure_ascii=False,
                    indent=4,
                    default=str,
                )
                + "\n"
            ).encode("utf-8")
            manifest_path = _remote_join(target_directory, manifest_name)
            ftp.cwd(target_directory)
            ftp.storbinary(
                f"STOR {manifest_name}",
                io.BytesIO(manifest_bytes),
            )
            uploaded.append(manifest_path)
            logging.info("FTP transfer complete in %.3fs", perf_counter() - started)

            return UploadResult(
                remote_directory=target_directory,
                files=tuple(uploaded),
                manifest_path=manifest_path,
            )

    def _require_ftp(self) -> ftplib.FTP:
        if self._ftp is None:
            raise FtpServiceError("FTP 连接已断开，请重新连接")
        return self._ftp

    def _current_directory(self) -> str:
        ftp = self._require_ftp()
        try:
            return _normalize_remote_path(ftp.pwd())
        except Exception:
            logging.warning("FTP working directory unavailable", exc_info=True)
            return "/"

    def _entries(self, remote_path: str) -> dict[str, str]:
        ftp = self._require_ftp()
        try:
            return {
                name: (str(facts.get("type", "")).lower() if isinstance(facts, dict) else "")
                for name, facts in ftp.mlsd(remote_path, facts=["type"])
                if _safe_segment(name)
            }
        except (ftplib.error_perm, ftplib.error_temp, AttributeError):
            logging.debug("Using fallback FTP listing for %s", remote_path, exc_info=True)
            return self._fallback_entries(remote_path)

    def _fallback_entries(self, remote_path: str) -> dict[str, str]:
        ftp = self._require_ftp()
        names = ftp.nlst(remote_path)
        result: dict[str, str] = {}
        original = ftp.pwd()
        for raw_name in names:
            name = posixpath.basename(raw_name.rstrip("/"))
            if not _safe_segment(name) or name in {".", ".."}:
                continue
            candidate = _remote_join(remote_path, name)
            try:
                ftp.cwd(candidate)
                result[name] = "dir"
            except ftplib.error_perm:
                result[name] = "file"
            finally:
                try:
                    ftp.cwd(original)
                except ftplib.error_perm:
                    logging.warning("Could not restore FTP directory", exc_info=True)
        return result

    def _list_directories(self, parent: str) -> tuple[RemoteOption, ...]:
        options: list[RemoteOption] = []
        for name, entry_type in self._entries(parent).items():
            if (
                entry_type == "dir"
                and not name.startswith(".")
                and name not in IGNORED_DIRECTORIES
            ):
                options.append(
                    RemoteOption(
                        name=name,
                        path=_remote_join(parent, name),
                    )
                )
        return tuple(sorted(options, key=lambda option: option.name.casefold()))

    def _read_task_step(self, task_path: str) -> str | None:
        ftp = self._require_ftp()
        entries = self._entries(task_path)
        filename = next((name for name in TASK_MANIFESTS if name in entries), None)
        if filename is None:
            return None

        buffer = io.BytesIO()
        try:
            ftp.retrbinary(f"RETR {_remote_join(task_path, filename)}", buffer.write)
        except (ftplib.error_perm, ftplib.error_temp):
            logging.debug("Cannot retrieve manifest in %s", task_path, exc_info=True)
            return None
        return _manifest_step(buffer.getvalue())

    @staticmethod
    def _ensure_directory(ftp: ftplib.FTP, remote_directory: str) -> None:
        safe_path = _normalize_remote_path(remote_directory)
        original = "/"
        try:
            original = ftp.pwd()
        except ftplib.all_errors:
            logging.warning("Could not determine FTP working directory", exc_info=True)

        current = "/"
        try:
            for segment in safe_path.strip("/").split("/"):
                current = _remote_join(current, segment)
                try:
                    ftp.cwd(current)
                except ftplib.error_perm:
                    ftp.mkd(current)
                    ftp.cwd(current)
        finally:
            try:
                ftp.cwd(original)
            except ftplib.all_errors:
                logging.warning("Could not restore FTP directory", exc_info=True)
