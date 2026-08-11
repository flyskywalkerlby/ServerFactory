from __future__ import annotations

import base64
import importlib.util
import json
from pathlib import Path


def load_client_module():
    client_path = Path(__file__).resolve().parents[1] / "clients" / "flux2-klein.py"
    spec = importlib.util.spec_from_file_location("flux2_klein_client", client_path)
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


def test_flux2_klein_client_uploads_multipart_and_writes_outputs(tmp_path: Path) -> None:
    module = load_client_module()
    image_path = tmp_path / "input.png"
    image_path.write_bytes(b"fake-source-png")
    output_dir = tmp_path / "outputs"
    response_body = {
        "model": "flux2-klein",
        "prompt_id": "prompt-1",
        "status": {"status_str": "success"},
        "parameters": {
            "prompt": "make the background rainy at night",
            "negative_prompt": "low quality",
            "seed": 12345,
            "steps": 8,
            "cfg": 1.2,
            "megapixels": 1.5,
            "batch_size": 2,
            "filename_prefix": "serverfactory/flux2-klein/test",
            "staged_input": "serverfactory/flux2-klein/input.png",
        },
        "outputs": [
            {
                "node_id": "28",
                "kind": "images",
                "filename": "flux2_klein_00001_.png",
                "subfolder": "",
                "type": "output",
                "size_bytes": 20,
                "content_base64": base64.b64encode(b"fake-flux2-klein").decode("ascii"),
            }
        ],
    }
    opener = FakeOpener(FakeResponse(json.dumps(response_body).encode("utf-8")))

    result = module.edit(
        image_path,
        "make the background rainy at night",
        output_dir,
        base_url="http://server:8866",
        token="secret",
        negative_prompt="low quality",
        seed=12345,
        steps=8,
        cfg=1.2,
        megapixels=1.5,
        batch_size=2,
        filename_prefix="serverfactory/flux2-klein/test",
        return_files=True,
        timeout=33.0,
        request_timeout=44.0,
        opener=opener,
    )

    request = opener.requests[0]["request"]
    body = request.data
    assert result == response_body
    assert opener.requests[0]["timeout"] == 44.0
    assert (output_dir / "flux2_klein_00001_.png").read_bytes() == b"fake-flux2-klein"
    assert json.loads((output_dir / "run_manifest.json").read_text(encoding="utf-8")) == response_body
    assert request.full_url == "http://server:8866/v1/images/edits"
    assert request.headers["Authorization"] == "Bearer secret"
    assert request.headers["Content-type"].startswith("multipart/form-data; boundary=")
    assert b'name="model"' in body
    assert b"flux2-klein" in body
    assert b'name="prompt"' in body
    assert b"make the background rainy at night" in body
    assert b'name="megapixels"' in body
    assert b"1.5" in body
    assert b'name="batch_size"' in body
    assert b"2" in body
    assert b'name="image"; filename="input.png"' in body
    assert b"fake-source-png" in body


def test_flux2_klein_client_cli_passes_arguments(monkeypatch, tmp_path: Path) -> None:
    module = load_client_module()
    image_path = tmp_path / "input.png"
    output_dir = tmp_path / "outputs"
    calls = []

    def fake_edit(*args, **kwargs):
        calls.append({"args": args, "kwargs": kwargs})
        return {"prompt_id": "prompt-1", "status": {"status_str": "success"}, "outputs": []}

    monkeypatch.setattr(module, "edit", fake_edit)

    exit_code = module.main(
        [
            "--image",
            str(image_path),
            "--prompt",
            "make the background rainy at night",
            "--output-dir",
            str(output_dir),
            "--base-url",
            "http://server:8866",
            "--token",
            "abc",
            "--negative-prompt",
            "low quality",
            "--seed",
            "12345",
            "--steps",
            "8",
            "--cfg",
            "1.2",
            "--megapixels",
            "1.5",
            "--batch-size",
            "2",
            "--filename-prefix",
            "serverfactory/flux2-klein/test",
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
            "args": (image_path, "make the background rainy at night", output_dir),
            "kwargs": {
                "base_url": "http://server:8866",
                "token": "abc",
                "negative_prompt": "low quality",
                "seed": 12345,
                "steps": 8,
                "cfg": 1.2,
                "megapixels": 1.5,
                "batch_size": 2,
                "filename_prefix": "serverfactory/flux2-klein/test",
                "return_files": False,
                "timeout": 33.0,
                "request_timeout": 44.0,
            },
        }
    ]
