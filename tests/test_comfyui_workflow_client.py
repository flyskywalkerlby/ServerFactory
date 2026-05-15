from __future__ import annotations

import base64
import importlib.util
import json
from pathlib import Path


def load_client_module():
    client_path = Path(__file__).resolve().parents[1] / "clients" / "comfyui-workflow.py"
    spec = importlib.util.spec_from_file_location("comfyui_workflow_client", client_path)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class FakeResponse:
    def __init__(self, body: bytes) -> None:
        self._body = body

    def __enter__(self) -> "FakeResponse":
        return self

    def __exit__(self, *_: object) -> None:
        return None

    def read(self) -> bytes:
        return self._body


class FakeOpener:
    def __init__(self, response: FakeResponse) -> None:
        self.response = response
        self.requests = []

    def __call__(self, request, timeout: float):
        self.requests.append({"request": request, "timeout": timeout})
        return self.response


def test_comfyui_workflow_client_writes_outputs_and_manifest(tmp_path: Path) -> None:
    module = load_client_module()
    workflow_path = tmp_path / "workflow.json"
    workflow_path.write_bytes(b'{"1": {}}')
    output_dir = tmp_path / "outputs"
    response_body = {
        "model": "comfyui-workflow",
        "prompt_id": "prompt-1",
        "status": {"status_str": "success"},
        "staged_inputs": [],
        "outputs": [
            {
                "node_id": "22",
                "kind": "images",
                "filename": "ComfyUI_00001_.png",
                "subfolder": "",
                "type": "output",
                "size_bytes": 16,
                "content_base64": base64.b64encode(b"fake-image").decode("ascii"),
            }
        ],
    }
    opener = FakeOpener(FakeResponse(json.dumps(response_body).encode("utf-8")))

    result = module.run_workflow(
        workflow_path,
        output_dir,
        base_url="http://server:8000",
        token="secret",
        workflow_base_dir="/tmp/workflows",
        return_files=True,
        timeout=33.0,
        request_timeout=44.0,
        opener=opener,
    )

    request = opener.requests[0]["request"]
    body = request.data
    assert result == response_body
    assert opener.requests[0]["timeout"] == 44.0
    assert (output_dir / "ComfyUI_00001_.png").read_bytes() == b"fake-image"
    assert json.loads((output_dir / "run_manifest.json").read_text(encoding="utf-8")) == response_body
    assert request.full_url == "http://server:8000/v1/comfyui/workflows"
    assert request.headers["Authorization"] == "Bearer secret"
    assert request.headers["Content-type"].startswith("multipart/form-data; boundary=")
    assert b'name="model"' in body
    assert b"comfyui-workflow" in body
    assert b'name="workflow_base_dir"' in body
    assert b"/tmp/workflows" in body
    assert b'name="return_files"' in body
    assert b"true" in body
    assert b'name="timeout"' in body
    assert b"33.0" in body
    assert b'name="workflow"; filename="workflow.json"' in body
    assert b'{"1": {}}' in body


def test_comfyui_workflow_client_cli_passes_arguments(monkeypatch, tmp_path: Path) -> None:
    module = load_client_module()
    workflow_path = tmp_path / "workflow.json"
    output_dir = tmp_path / "outputs"
    calls = []

    def fake_run_workflow(*args, **kwargs):
        calls.append({"args": args, "kwargs": kwargs})
        return {"prompt_id": "prompt-1", "status": {"status_str": "success"}, "outputs": []}

    monkeypatch.setattr(module, "run_workflow", fake_run_workflow)

    exit_code = module.main(
        [
            "--workflow",
            str(workflow_path),
            "--output-dir",
            str(output_dir),
            "--base-url",
            "http://server:8000",
            "--token",
            "abc",
            "--workflow-base-dir",
            "/tmp/workflows",
            "--no-return-files",
            "--timeout",
            "33",
            "--request-timeout",
            "44",
        ]
    )

    assert exit_code == 0
    assert calls == [
        {
            "args": (workflow_path, output_dir),
            "kwargs": {
                "base_url": "http://server:8000",
                "token": "abc",
                "workflow_base_dir": "/tmp/workflows",
                "return_files": False,
                "timeout": 33.0,
                "request_timeout": 44.0,
            },
        }
    ]
