from __future__ import annotations

import base64
import configparser
import ctypes
import io
import json
import logging
import os
import sys
from ctypes import wintypes
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from calibration_handoff.models.domain import ConnectionForm, SubmitType


SETTINGS_FILENAME = "calibration_handoff.ini"


@dataclass(slots=True)
class SavedSettings:
    connection_form: ConnectionForm = field(default_factory=ConnectionForm)
    project: str = ""
    entity: str = ""
    task: str = ""
    submit_type: SubmitType | None = None
    comment: str = ""
    publish_options: dict[str, Any] = field(default_factory=dict)


class _DataBlob(ctypes.Structure):
    _fields_ = [
        ("cbData", wintypes.DWORD),
        ("pbData", ctypes.POINTER(ctypes.c_ubyte)),
    ]


def _dpapi(data: bytes, protect: bool) -> bytes:
    if os.name != "nt":
        raise OSError("DPAPI is only available on Windows")

    buffer = ctypes.create_string_buffer(data, len(data))
    input_blob = _DataBlob(
        len(data),
        ctypes.cast(buffer, ctypes.POINTER(ctypes.c_ubyte)),
    )
    output_blob = _DataBlob()
    crypt32 = ctypes.windll.crypt32
    kernel32 = ctypes.windll.kernel32
    function = crypt32.CryptProtectData if protect else crypt32.CryptUnprotectData
    if protect:
        result = function(
            ctypes.byref(input_blob),
            "Calibration Handoff",
            None,
            None,
            None,
            0x1,
            ctypes.byref(output_blob),
        )
    else:
        result = function(
            ctypes.byref(input_blob),
            None,
            None,
            None,
            None,
            0x1,
            ctypes.byref(output_blob),
        )
    if not result:
        raise ctypes.WinError()
    try:
        return ctypes.string_at(output_blob.pbData, output_blob.cbData)
    finally:
        kernel32.LocalFree(output_blob.pbData)


def _protect_password(password: str) -> str:
    if not password:
        return ""
    encrypted = _dpapi(password.encode("utf-8"), protect=True)
    return "dpapi:" + base64.b64encode(encrypted).decode("ascii")


def _unprotect_password(value: str) -> str:
    if not value:
        return ""
    if not value.startswith("dpapi:"):
        return ""
    try:
        encrypted = base64.b64decode(value.removeprefix("dpapi:"), validate=True)
        return _dpapi(encrypted, protect=False).decode("utf-8")
    except (OSError, ValueError, UnicodeDecodeError):
        logging.warning("Could not decrypt saved password")
        return ""


class SettingsStore:
    def __init__(self, path: Path | None = None) -> None:
        self.path = path or self.default_path()

    @staticmethod
    def default_path() -> Path:
        if getattr(sys, "frozen", False):
            return Path(sys.executable).resolve().parent / SETTINGS_FILENAME
        return Path(__file__).resolve().parents[3] / SETTINGS_FILENAME

    def load(self, *, reset_publish_options: bool = False) -> SavedSettings:
        if not self.path.is_file():
            return SavedSettings()

        parser = configparser.ConfigParser(interpolation=None)
        try:
            parser.read(self.path, encoding="utf-8")
            ftp = parser["ftp"] if parser.has_section("ftp") else {}
            metadata = (
                parser["metadata"] if parser.has_section("metadata") else {}
            )
            content = parser["content"] if parser.has_section("content") else {}
            if reset_publish_options and content.get("publish_options_json", "{}") != "{}":
                content["publish_options_json"] = "{}"
                try:
                    self._write(parser)
                except OSError:
                    logging.exception("Could not clear publish options in %s", self.path)

            submit_raw = str(metadata.get("submit_type", "")).strip()
            try:
                submit_type = SubmitType(submit_raw) if submit_raw else None
            except ValueError:
                logging.warning("Invalid saved submission type")
                submit_type = None

            return SavedSettings(
                connection_form=ConnectionForm(
                    host=str(ftp.get("host", "")),
                    port=str(ftp.get("port", "21")),
                    username=str(ftp.get("username", "")),
                    password=_unprotect_password(str(ftp.get("password", ""))),
                ),
                project=str(metadata.get("project", "")),
                entity=str(metadata.get("entity", "")),
                task=str(metadata.get("task", "")),
                submit_type=submit_type,
                comment=self._decode_json(str(content.get("comment_json", ""))),
                publish_options=self._decode_json(
                    str(content.get("publish_options_json", "")),
                    expected=dict,
                ),
            )
        except (OSError, configparser.Error, TypeError, UnicodeDecodeError) as exc:
            # Parser exceptions may include lines containing credentials.
            logging.warning("Could not load %s (%s)", self.path, type(exc).__name__)
            return SavedSettings()

    def save(self, settings: SavedSettings) -> None:
        parser = configparser.ConfigParser(interpolation=None)
        parser["ftp"] = {
            "host": settings.connection_form.host.strip(),
            "port": settings.connection_form.port.strip(),
            "username": settings.connection_form.username.strip(),
            "password": _protect_password(settings.connection_form.password),
        }
        parser["metadata"] = {
            "project": settings.project,
            "entity": settings.entity,
            "task": settings.task,
            "submit_type": (
                settings.submit_type.value if settings.submit_type else ""
            ),
        }
        parser["content"] = {
            "comment_json": json.dumps(settings.comment, ensure_ascii=False),
            "publish_options_json": json.dumps(
                settings.publish_options,
                ensure_ascii=False,
                default=str,
            ),
        }

        self._write(parser)

    def _write(self, parser: configparser.ConfigParser) -> None:
        stream = io.StringIO()
        parser.write(stream)
        temporary = self.path.with_suffix(self.path.suffix + ".tmp")
        temporary.write_text(stream.getvalue(), encoding="utf-8")
        os.replace(temporary, self.path)

    @staticmethod
    def _decode_json(
        raw: str,
        *,
        expected: type = str,
    ) -> Any:
        if not raw:
            return expected()
        try:
            value = json.loads(raw)
        except json.JSONDecodeError:
            logging.warning("Invalid JSON in saved settings", exc_info=True)
            return expected()
        return value if isinstance(value, expected) else expected()
