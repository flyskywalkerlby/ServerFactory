from __future__ import annotations

import base64
import importlib.util
import json
from pathlib import Path


def load_client_module():
    client_path = Path(__file__).resolve().parents[1] / "clients" / "zimage-t2i.py"
    spec = importlib.util.spec_from_file_location("zimage_t2i_client", client_path)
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


def test_zimage_t2i_client_writes_outputs_and_manifest(tmp_path: Path) -> None:
    module = load_client_module()
    output_dir = tmp_path / "outputs"
    response_body = {
        "model": "zimage-t2i",
        "prompt_id": "prompt-1",
        "status": {"status_str": "success"},
        "parameters": {
            "prompt": "quiet mountain shrine",
            "negative_prompt": "low quality",
            "width": 1024,
            "height": 576,
            "seed": 12345,
            "steps": 12,
            "cfg": 1.5,
            "denoise": 0.9,
            "batch_size": 1,
            "filename_prefix": "serverfactory/zimage/test",
        },
        "outputs": [
            {
                "node_id": "22",
                "kind": "images",
                "filename": "zimage_00001_.png",
                "subfolder": "",
                "type": "output",
                "size_bytes": 15,
                "content_base64": base64.b64encode(b"fake-zimage").decode("ascii"),
            }
        ],
    }
    opener = FakeOpener(FakeResponse(json.dumps(response_body).encode("utf-8")))

    result = module.generate(
        "quiet mountain shrine",
        output_dir,
        base_url="http://server:8866",
        token="secret",
        negative_prompt="low quality",
        width=1024,
        height=576,
        seed=12345,
        steps=12,
        cfg=1.5,
        denoise=0.9,
        batch_size=1,
        filename_prefix="serverfactory/zimage/test",
        return_files=True,
        timeout=33.0,
        request_timeout=44.0,
        opener=opener,
    )

    request = opener.requests[0]["request"]
    body = request.data.decode("utf-8")
    assert result == response_body
    assert opener.requests[0]["timeout"] == 44.0
    assert (output_dir / "zimage_00001_.png").read_bytes() == b"fake-zimage"
    assert json.loads((output_dir / "run_manifest.json").read_text(encoding="utf-8")) == response_body
    assert request.full_url == "http://server:8866/v1/images/generations"
    assert request.headers["Authorization"] == "Bearer secret"
    assert request.headers["Content-type"] == "application/x-www-form-urlencoded"
    assert "model=zimage-t2i" in body
    assert "prompt=quiet+mountain+shrine" in body
    assert "negative_prompt=low+quality" in body
    assert "width=1024" in body
    assert "height=576" in body
    assert "seed=12345" in body
    assert "steps=12" in body
    assert "cfg=1.5" in body
    assert "denoise=0.9" in body
    assert "batch_size=1" in body
    assert "filename_prefix=serverfactory%2Fzimage%2Ftest" in body
    assert "return_files=true" in body
    assert "timeout=33.0" in body


def test_zimage_t2i_client_cli_passes_arguments(monkeypatch, tmp_path: Path) -> None:
    module = load_client_module()
    output_dir = tmp_path / "outputs"
    calls = []

    def fake_generate(*args, **kwargs):
        calls.append({"args": args, "kwargs": kwargs})
        return {"prompt_id": "prompt-1", "status": {"status_str": "success"}, "outputs": []}

    monkeypatch.setattr(module, "generate", fake_generate)

    exit_code = module.main(
        [
            "--prompt",
            "quiet mountain shrine",
            "--output-dir",
            str(output_dir),
            "--base-url",
            "http://server:8866",
            "--token",
            "abc",
            "--negative-prompt",
            "low quality",
            "--width",
            "1024",
            "--height",
            "576",
            "--seed",
            "12345",
            "--steps",
            "12",
            "--cfg",
            "1.5",
            "--denoise",
            "0.9",
            "--batch-size",
            "1",
            "--filename-prefix",
            "serverfactory/zimage/test",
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
            "args": ("quiet mountain shrine", output_dir),
            "kwargs": {
                "base_url": "http://server:8866",
                "token": "abc",
                "negative_prompt": "low quality",
                "width": 1024,
                "height": 576,
                "seed": 12345,
                "steps": 12,
                "cfg": 1.5,
                "denoise": 0.9,
                "batch_size": 1,
                "filename_prefix": "serverfactory/zimage/test",
                "return_files": False,
                "timeout": 33.0,
                "request_timeout": 44.0,
            },
        }
    ]
