from __future__ import annotations

from dataclasses import dataclass, field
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


@dataclass(slots=True)
class TexOption:
    ma_file: str = ""
    src_tex_files: list[str] = field(default_factory=list)
    turntable_frame_step: int = 4

@dataclass(slots=True)
class FurOption:
    ma_file: str = ''

@dataclass(slots=True)
class RigOption:
    ma_file: str = ''
    submit_picker_files: list[str] = field(default_factory=list)

@dataclass(slots=True)
class LayOption:
    ma_file: str = ''

@dataclass(slots=True)
class ModOption:
    ma_file: str = ''
    zb_file: str = ''
    extra_files: list[str] = field(default_factory=list)

@dataclass(slots=True)
class BlkOption:
    ma_file: str = ''
    is_split_task: bool = False

@dataclass(slots=True)
class AniOption:
    ma_file: str = ''
    is_split_task: bool = False


PUBLISH_OPTION_COMPONENTS = {
    "mod": ModOption,
    "tex": TexOption,
    "fur": FurOption,
    "rig": RigOption,
    "lay": LayOption,
    "blk": BlkOption,
    "ani": AniOption,
}
