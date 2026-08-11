from __future__ import annotations

import base64
import importlib.util
import json
from pathlib import Path


def load_client_module():
    client_path = Path(__file__).resolve().parents[1] / "clients" / "blender-python.py"
    spec = importlib.util.spec_from_file_location("blender_python_client", client_path)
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


def test_blender_python_client_uploads_script_assets_and_writes_outputs(tmp_path: Path) -> None:
    module = load_client_module()
    script_path = tmp_path / "scene.py"
    texture_path = tmp_path / "texture.png"
    script_path.write_bytes(b"import bpy\n")
    texture_path.write_bytes(b"fake-texture")
    output_dir = tmp_path / "outputs"
    response_body = {
        "model": "blender-python",
        "run_id": "run-1",
        "status": "success",
        "exit_code": 0,
        "outputs": [
            {
                "filename": "render.png",
                "relative_path": "render.png",
                "size_bytes": 15,
                "content_base64": base64.b64encode(b"fake-render-png").decode("ascii"),
            }
        ],
    }
    opener = FakeOpener(FakeResponse(json.dumps(response_body).encode("utf-8")))

    result = module.run_blender_script(
        script_path,
        output_dir,
        base_url="http://server:8866",
        token="secret",
        assets=[texture_path],
        params='{"camera":"front"}',
        return_files=True,
        timeout=33.0,
        request_timeout=44.0,
        opener=opener,
    )

    request = opener.requests[0]["request"]
    body = request.data
    assert result == response_body
    assert opener.requests[0]["timeout"] == 44.0
    assert (output_dir / "render.png").read_bytes() == b"fake-render-png"
    assert json.loads((output_dir / "run_manifest.json").read_text(encoding="utf-8")) == response_body
    assert request.full_url == "http://server:8866/v1/blender/scripts"
    assert request.headers["Authorization"] == "Bearer secret"
    assert request.headers["Content-type"].startswith("multipart/form-data; boundary=")
    assert b'name="model"' in body
    assert b"blender-python" in body
    assert b'name="params"' in body
    assert b'{"camera":"front"}' in body
    assert b'name="script"; filename="scene.py"' in body
    assert b"import bpy" in body
    assert b'name="assets"; filename="texture.png"' in body
    assert b"fake-texture" in body


def test_blender_python_client_cli_passes_arguments(monkeypatch, tmp_path: Path) -> None:
    module = load_client_module()
    script_path = tmp_path / "scene.py"
    asset_path = tmp_path / "texture.png"
    output_dir = tmp_path / "outputs"
    calls = []

    def fake_run_blender_script(*args, **kwargs):
        calls.append({"args": args, "kwargs": kwargs})
        return {"run_id": "run-1", "status": "success", "outputs": []}

    monkeypatch.setattr(module, "run_blender_script", fake_run_blender_script)

    exit_code = module.main(
        [
            "--script",
            str(script_path),
            "--asset",
            str(asset_path),
            "--params",
            '{"camera":"front"}',
            "--output-dir",
            str(output_dir),
            "--base-url",
            "http://server:8866",
            "--token",
            "abc",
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
            "args": (script_path, output_dir),
            "kwargs": {
                "base_url": "http://server:8866",
                "token": "abc",
                "assets": [asset_path],
                "params": '{"camera":"front"}',
                "return_files": False,
                "timeout": 33.0,
                "request_timeout": 44.0,
            },
        }
    ]
