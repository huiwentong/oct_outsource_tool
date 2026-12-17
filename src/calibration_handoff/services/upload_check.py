from __future__ import annotations

from dataclasses import fields
from pathlib import Path, PurePosixPath
from typing import Any, TYPE_CHECKING
from pprint import pprint
from calibration_handoff.models.domain import (
    PUBLISH_OPTION_COMPONENTS,
    SelectedEntry,
    SelectedEntryKind,
)

if TYPE_CHECKING:
    from calibration_handoff.services.ftp_service import UploadPlan


class UploadCheckError(ValueError):
    """A user-correctable problem with a publish file reference."""


def resolve_publish_options(
    step: str, options: dict[str, Any], plan: UploadPlan
) -> dict[str, Any]:
    """Map file fields to the exact names used in the FTP manifest."""
    model = PUBLISH_OPTION_COMPONENTS.get(step.strip().lower())
    result = dict(options)
    if not model:
        return result

    local = {}
    relative = {}
    for item, remote in plan:
        if item.category == "upload":
            local.setdefault(item.local_path.absolute(), []).append(remote)
            relative[remote.casefold()] = remote

    def resolve(field: str, value: Any, *, allow_folder: bool = False) -> list[str]:
        if not isinstance(value, str) or not value.strip():
            raise UploadCheckError(f"{field} 需要填写文件路径。")
        path = value.strip().replace("\\", "/")
        source = Path(path)
        if source.is_absolute():
            matches = local.get(source, [])
            if not matches:
                # A mapped drive and its UNC share may name the same file.
                source = source.resolve()
                matches = local.get(source, [])
            if len(matches) > 1:
                raise UploadCheckError(
                    f"{field} 对应多个上传路径，请填写具体的相对路径：\n" + "\n".join(matches)
                )
            if matches:
                return matches
            if allow_folder:
                # Only match directories represented in the plan, never a parent
                # outside a selected root or a file selected solely as a preview.
                children = [
                    remote for item, remote in plan
                    if item.category == "upload"
                    and source in item.local_path.absolute().parents[:len(item.relative_path.parts) - 1]
                ]
                if children:
                    return children
        else:
            key = PurePosixPath(path).as_posix().casefold()
            if key in relative:
                return [relative[key]]
            if allow_folder:
                children = [remote for name, remote in relative.items() if name.startswith(key + "/")]
                if children:
                    return children
        if allow_folder:
            raise UploadCheckError(f"{field} 在 upload_files 中没有匹配的文件，请检查路径或目录是否为空：\n{value}")
        raise UploadCheckError(f"{field} 中的文件不在 upload_files 中：\n{value}")

    for field in fields(model):
        name = field.name
        if name.endswith("_file"):
            result[name] = resolve(name, options.get(name))[0]
        elif name.endswith("_files"):
            values = options.get(name)
            if not isinstance(values, list) or not values:
                raise UploadCheckError(f"{name} 需要填写至少一个文件路径。")
            paths = []
            for i, value in enumerate(values):
                paths.extend(resolve(f"{name}[{i}]", value, allow_folder=name == "extra_files"))
            result[name] = list(dict.fromkeys(paths)) if name == "extra_files" else paths
    return result


def check_required_fields(submission: dict[str, Any]) -> str | None:
    """只做无需访问文件系统的检查。"""
    if len(submission["comment"]) < 5:
        return "提交备注不能少于5个字符"
    if submission["submit_type"] != "publish":
        return None
    options = submission["publish_options"]
    for key, value in options.items():
        if not value and value is not False:
            return f"publish_options中的{key}值为空！请给定信息再行提交!"

    model = PUBLISH_OPTION_COMPONENTS.get(submission["step"].strip().lower())
    if model:
        for field in fields(model):
            value = options.get(field.name)
            if field.type in ("bool", bool):
                if not isinstance(value, bool):
                    return f"{field.name} 需要布尔值。"
            elif field.name.endswith("_file"):
                if not isinstance(value, str) or not value.strip():
                    return f"{field.name} 需要填写文件路径。"
            elif field.name.endswith("_files"):
                if not isinstance(value, list) or not value or any(
                    not isinstance(path, str) or not path.strip() for path in value
                ):
                    return f"{field.name} 需要填写有效的文件路径。"
    return None


def check_publish_files(
    submission: dict[str, Any], *, upload_plan: UploadPlan | None = None
) -> str | None:
    """检查提交副本并将文件路径替换为 FTP 相对路径。"""
    options = submission["publish_options"]
    step = submission["step"]
    if submission["submit_type"] != "publish" or step.strip().lower() not in PUBLISH_OPTION_COMPONENTS:
        return None

    from calibration_handoff.services.ftp_service import FtpServiceError, build_upload_plan

    try:
        if upload_plan is None:
            entries = (
                SelectedEntry(path, Path(path).name, SelectedEntryKind.FILE)
                for path in submission["upload_files"]
            )
            upload_plan = build_upload_plan(entries, ())
        submission["publish_options"] = resolve_publish_options(step, options, upload_plan)
    except (UploadCheckError, FtpServiceError, OSError) as exc:
        return str(exc)
    return None


def check_before_upload(
    submission: dict[str, Any], *, upload_plan: UploadPlan | None = None
) -> str | None:
    """控制器在扫描前已检查必填项，独立调用时也执行相同检查。"""
    pprint({**submission, "ftp": {**submission.get("ftp", {}), "password": "***"}})
    if upload_plan is None:
        problem = check_required_fields(submission)
        if problem:
            return problem
    problem = check_publish_files(submission, upload_plan=upload_plan)
    if problem:
        return problem

    
    # return "测试，不能提交"
    return None
