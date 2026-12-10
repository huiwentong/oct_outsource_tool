from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen

from calibration_handoff.models.domain import (
    ConnectResult,
    ConnectionForm,
    RemoteOption,
    TaskOption,
)


class CatalogApiError(RuntimeError):
    pass


def _as_name(value: Any) -> str | None:
    if isinstance(value, str):
        return value.strip() or None
    if isinstance(value, Mapping):
        for key in ("name", "content", "code"):
            candidate = value.get(key)
            if isinstance(candidate, str) and candidate.strip():
                return candidate.strip()
    return None


def _as_options(values: Sequence[Any]) -> tuple[RemoteOption, ...]:
    output: list[RemoteOption] = []
    seen: set[str] = set()
    for value in values:
        name = _as_name(value)
        if name and name not in seen:
            seen.add(name)
            output.append(RemoteOption(name=name, path=name))
    return tuple(output)


class CatalogApiService:
    def __init__(
        self,
        api_port: int = 8001,
        timeout: float = 15.0,
    ) -> None:
        self._api_port = api_port
        self._timeout = timeout
        self._base_url = ""
        self._token: str | None = None
        self._projects: tuple[RemoteOption, ...] = ()
        self._entities: tuple[RemoteOption, ...] = ()
        self._steps: tuple[str, ...] = ()

    @property
    def is_authenticated(self) -> bool:
        return self._token is not None

    def connect(self, form: ConnectionForm) -> ConnectResult:
        self.disconnect()
        host = self._api_host(form.host)
        self._base_url = f"http://{host}:{self._api_port}"

        auth_payload = self._request_json(
            "/auth/token",
            method="POST",
            body={
                "vendor": form.username.strip(),
                "passwd": form.password,
            },
        )
        token = auth_payload.get("access_token") or auth_payload.get("token")
        if not isinstance(token, str) or not token:
            raise CatalogApiError("API 登录成功，但响应中没有 access_token")
        self._token = token

        fields_payload = self._request_json(
            "/all_available_fields",
            method="GET",
            authenticated=True,
        )
        fields = fields_payload.get("sg_data")
        if not isinstance(fields, Mapping):
            fields = fields_payload.get("categories")
        if not isinstance(fields, Mapping):
            raise CatalogApiError("权限接口响应中没有 sg_data/categories")

        self._projects = _as_options(self._as_list(fields.get("project")))
        self._entities = _as_options(self._as_list(fields.get("entity")))
        self._steps = tuple(
            option.name for option in _as_options(self._as_list(fields.get("step")))
        )
        return ConnectResult(projects=self._projects, root_path="")

    def list_entities(self, project: str) -> tuple[RemoteOption, ...]:
        self._require_token()
        return self._entities

    def list_tasks(
        self,
        project: str,
        entity: str,
    ) -> tuple[TaskOption, ...]:
        params = urlencode({"project": project, "entity": entity})
        response = self._request_json(
            f"/query_sg_tasks?{params}",
            method="GET",
            authenticated=True,
        )
        rows = self._as_list(response.get("sg_data"))
        tasks: list[TaskOption] = []
        seen: set[str] = set()
        for row in rows:
            if not isinstance(row, Mapping):
                continue
            task_name = _as_name(row.get("content"))
            if not task_name or task_name in seen:
                continue
            seen.add(task_name)
            tasks.append(
                TaskOption(
                    name=task_name,
                    path=task_name,
                    step="",
                    step_source="api",
                )
            )
        return tuple(tasks)

    def get_task_step(
        self,
        project: str,
        entity: str,
        task_name: str,
    ) -> str:
        token = self._require_token()
        response = self._request_json(
            "/query_sg_entity_task",
            method="POST",
            authenticated=True,
            body={
                "token": token,
                "project": project,
                "entity": entity,
                "task_name": [task_name],
            },
        )
        rows = self._as_list(response.get("sg_data"))
        if len(rows) < 2 or not isinstance(rows[1], Mapping):
            raise CatalogApiError("任务接口没有返回 task_data")
        step = _as_name(rows[1].get("step"))
        if not step:
            raise CatalogApiError(f"任务 {task_name} 没有可识别的 Step")
        return step

    def disconnect(self) -> None:
        self._token = None
        self._base_url = ""
        self._projects = ()
        self._entities = ()
        self._steps = ()

    def _request_json(
        self,
        path: str,
        *,
        method: str,
        authenticated: bool = False,
        body: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        if not self._base_url:
            raise CatalogApiError("API 尚未连接")
        headers = {"Accept": "application/json"}
        if authenticated:
            headers["token"] = self._require_token()

        data = None
        if body is not None:
            data = json.dumps(body, ensure_ascii=False).encode("utf-8")
            headers["Content-Type"] = "application/json"

        request = Request(
            f"{self._base_url}{path}",
            data=data,
            headers=headers,
            method=method,
        )
        try:
            with urlopen(request, timeout=self._timeout) as response:
                raw = response.read()
        except HTTPError as exc:
            detail = self._http_error_detail(exc)
            raise CatalogApiError(
                f"API 请求失败（HTTP {exc.code}）：{detail}"
            ) from exc
        except URLError as exc:
            raise CatalogApiError(
                f"无法访问 API {self._base_url}：{exc.reason}"
            ) from exc
        except TimeoutError as exc:
            raise CatalogApiError(f"API 请求超时：{self._base_url}") from exc

        try:
            payload = json.loads(raw.decode("utf-8-sig"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise CatalogApiError("API 返回了无法解析的 JSON") from exc
        if not isinstance(payload, dict):
            raise CatalogApiError("API 返回格式不是 JSON 对象")
        status = str(payload.get("status", "")).lower()
        if status and status not in {"success", "ok"}:
            detail = payload.get("detail") or payload.get("message") or status
            raise CatalogApiError(f"API 返回失败：{detail}")
        return payload

    @staticmethod
    def _http_error_detail(error: HTTPError) -> str:
        try:
            raw = error.read().decode("utf-8-sig")
            payload = json.loads(raw)
            if isinstance(payload, dict):
                detail = payload.get("detail") or payload.get("message")
                if detail:
                    return str(detail)
            return raw or str(error.reason)
        except Exception:
            return str(error.reason)

    def _require_token(self) -> str:
        if not self._token:
            raise CatalogApiError("API 登录状态已失效，请重新连接")
        return self._token

    @staticmethod
    def _as_list(value: Any) -> list[Any]:
        if isinstance(value, list):
            return value
        if isinstance(value, tuple):
            return list(value)
        return []

    @staticmethod
    def _api_host(value: str) -> str:
        raw = value.strip().rstrip("/")
        if "://" in raw:
            parsed = urlsplit(raw)
            if parsed.hostname:
                return parsed.hostname
        return raw
