from __future__ import annotations

import json
import threading
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.parse import parse_qs, urlparse

import pytest

from calibration_handoff.models.domain import ConnectionForm
from calibration_handoff.services.catalog_api import CatalogApiService


class ApiHandler(BaseHTTPRequestHandler):
    def _send(self, payload: dict[str, Any], status: int = 200) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self) -> None:
        length = int(self.headers.get("Content-Length", "0"))
        body = json.loads(self.rfile.read(length) or b"{}")
        if self.path == "/auth/token":
            assert body == {"vendor": "user", "passwd": "pw"}
            self._send({"access_token": "test-token", "token_type": "bearer"})
            return
        if self.path == "/query_sg_entity_task":
            assert self.headers.get("token") == "test-token"
            assert body == {
                "token": "test-token",
                "project": "Project A",
                "entity": "Hero",
                "task_name": ["Model"],
            }
            self._send(
                {
                    "status": "success",
                    "sg_data": [
                        {"type": "Asset", "code": "Hero"},
                        {"type": "Task", "step": "mod"},
                    ],
                }
            )
            return
        self._send({"detail": "Not found"}, 404)

    def do_GET(self) -> None:
        assert self.headers.get("token") == "test-token"
        parsed = urlparse(self.path)
        if parsed.path == "/all_available_fields":
            self._send(
                {
                    "status": "success",
                    "sg_data": {
                        "project": ["Project A"],
                        "entity": ["Hero", "Prop"],
                        "step": ["mod"],
                    },
                }
            )
            return
        if parsed.path == "/query_sg_tasks":
            query = parse_qs(parsed.query)
            assert query == {"project": ["Project A"], "entity": ["Hero"]}
            self._send(
                {
                    "status": "success",
                    "sg_data": [
                        {"content": "Model", "step": {"name": "mod"}},
                        {"content": "Rig", "step": {"name": "rigging"}},
                    ],
                }
            )
            return
        self._send({"detail": "Not found"}, 404)

    def log_message(self, format: str, *args: object) -> None:
        pass


@pytest.fixture()
def api_server() -> Iterator[int]:
    server = ThreadingHTTPServer(("127.0.0.1", 0), ApiHandler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield port
    finally:
        server.shutdown()
        thread.join(timeout=3)
        server.server_close()


def test_catalog_api_workflow(api_server: int) -> None:
    service = CatalogApiService(api_port=api_server)
    result = service.connect(
        ConnectionForm(
            host="127.0.0.1",
            port="21",
            username="user",
            password="pw",
        )
    )
    assert [project.name for project in result.projects] == ["Project A"]
    assert [entity.name for entity in service.list_entities("Project A")] == [
        "Hero",
        "Prop",
    ]
    tasks = service.list_tasks("Project A", "Hero")
    assert [task.name for task in tasks] == ["Model", "Rig"]
    assert service.get_task_step("Project A", "Hero", "Model") == "mod"
    service.disconnect()
    assert not service.is_authenticated
