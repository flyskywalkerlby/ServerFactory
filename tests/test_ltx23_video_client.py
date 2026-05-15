from __future__ import annotations

import base64
import importlib.util
import json
from pathlib import Path


def load_client_module():
    client_path = Path(__file__).resolve().parents[1] / "clients" / "ltx23-video.py"
    spec = importlib.util.spec_from_file_location("ltx23_video_client", client_path)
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


def test_ltx23_video_client_writes_outputs_and_manifest(tmp_path: Path) -> None:
    module = load_client_module()
    output_dir = tmp_path / "outputs"
    response_body = {
        "model": "ltx23-video",
        "prompt_id": "prompt-1",
        "status": {"status_str": "success"},
        "parameters": {
            "positive_prompt": "cinematic shrine video",
            "negative_prompt": "low quality",
            "frames": 89,
            "fps": 30.0,
            "width": 960,
            "height": 544,
            "seed": 12345,
            "steps": 10,
            "filename_prefix": "serverfactory/ltx23/test",
        },
        "outputs": [
            {
                "node_id": "161",
                "kind": "gifs",
                "filename": "ltx23_00001.mp4",
                "subfolder": "serverfactory\\ltx23",
                "type": "output",
                "size_bytes": 14,
                "content_base64": base64.b64encode(b"fake-ltx23-mp4").decode("ascii"),
            }
        ],
    }
    opener = FakeOpener(FakeResponse(json.dumps(response_body).encode("utf-8")))

    result = module.generate(
        "cinematic shrine video",
        output_dir,
        base_url="http://server:8000",
        token="secret",
        negative_prompt="low quality",
        seconds=3,
        frames=89,
        fps=30.0,
        width=960,
        height=544,
        seed=12345,
        steps=10,
        filename_prefix="serverfactory/ltx23/test",
        return_files=True,
        timeout=33.0,
        request_timeout=44.0,
        opener=opener,
    )

    request = opener.requests[0]["request"]
    body = request.data.decode("utf-8")
    assert result == response_body
    assert opener.requests[0]["timeout"] == 44.0
    assert (output_dir / "ltx23_00001.mp4").read_bytes() == b"fake-ltx23-mp4"
    assert json.loads((output_dir / "run_manifest.json").read_text(encoding="utf-8")) == response_body
    assert request.full_url == "http://server:8000/v1/videos/generations"
    assert request.headers["Authorization"] == "Bearer secret"
    assert request.headers["Content-type"] == "application/x-www-form-urlencoded"
    assert "model=ltx23-video" in body
    assert "positive_prompt=cinematic+shrine+video" in body
    assert "negative_prompt=low+quality" in body
    assert "seconds=3" in body
    assert "frames=89" in body
    assert "fps=30.0" in body
    assert "width=960" in body
    assert "height=544" in body
    assert "seed=12345" in body
    assert "steps=10" in body
    assert "filename_prefix=serverfactory%2Fltx23%2Ftest" in body
    assert "return_files=true" in body
    assert "timeout=33.0" in body


def test_ltx23_video_client_cli_passes_arguments(monkeypatch, tmp_path: Path) -> None:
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
            "cinematic shrine video",
            "--output-dir",
            str(output_dir),
            "--base-url",
            "http://server:8000",
            "--token",
            "abc",
            "--negative-prompt",
            "low quality",
            "--seconds",
            "3",
            "--frames",
            "89",
            "--fps",
            "30",
            "--width",
            "960",
            "--height",
            "544",
            "--seed",
            "12345",
            "--steps",
            "10",
            "--filename-prefix",
            "serverfactory/ltx23/test",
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
            "args": ("cinematic shrine video", output_dir),
            "kwargs": {
                "base_url": "http://server:8000",
                "token": "abc",
                "negative_prompt": "low quality",
                "seconds": 3,
                "frames": 89,
                "fps": 30.0,
                "width": 960,
                "height": 544,
                "seed": 12345,
                "steps": 10,
                "filename_prefix": "serverfactory/ltx23/test",
                "return_files": False,
                "timeout": 33.0,
                "request_timeout": 44.0,
            },
        }
    ]
