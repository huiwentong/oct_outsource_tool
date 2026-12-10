from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class AsyncStatus(str, Enum):
    IDLE = "idle"
    LOADING = "loading"
    SUCCESS = "success"
    ERROR = "error"


class PageKey(str, Enum):
    CONNECTION = "connection"
    METADATA = "metadata"
    PUBLISH = "publish"


class SubmitType(str, Enum):
    DAILY = "daily"
    PUBLISH = "publish"


class SelectedEntryKind(str, Enum):
    FILE = "file"
    DIRECTORY = "directory"


@dataclass(slots=True, frozen=True)
class ConnectionForm:
    host: str = ""
    port: str = "21"
    username: str = ""
    password: str = ""


@dataclass(slots=True, frozen=True)
class RemoteOption:
    name: str
    path: str


@dataclass(slots=True, frozen=True)
class TaskOption(RemoteOption):
    step: str = ""
    step_source: str = "task_name"


@dataclass(slots=True, frozen=True)
class SelectedEntry:
    path: str
    name: str
    kind: SelectedEntryKind


@dataclass(slots=True, frozen=True)
class ConnectResult:
    projects: tuple[RemoteOption, ...]
    root_path: str


@dataclass(slots=True, frozen=True)
class UploadResult:
    remote_directory: str
    files: tuple[str, ...]
    manifest_path: str = ""


@dataclass(slots=True, frozen=True)
class ManifestContext:
    project: str
    entity_name: str
    task_step: str
    task_name: str
    comment: str
    publish_options: dict[str, object]
    asset_type: str = "asset"
