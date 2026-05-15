from __future__ import annotations

import base64
import importlib.util
import json
from pathlib import Path


def load_client_module():
    client_path = Path(__file__).resolve().parents[1] / "clients" / "sam3-image.py"
    spec = importlib.util.spec_from_file_location("sam3_image_client", client_path)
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


def test_sam3_image_client_writes_returned_masks(tmp_path: Path) -> None:
    module = load_client_module()
    image_path = tmp_path / "input.png"
    image_path.write_bytes(b"fake-image")
    output_dir = tmp_path / "masks"
    response_body = {
        "model": "sam3-image",
        "prompt": "doctor",
        "width": 2,
        "height": 2,
        "count": 1,
        "segments": [
            {
                "index": 0,
                "score": 0.875,
                "box": [0.0, 0.0, 1.0, 1.0],
                "mask_png_base64": base64.b64encode(b"fake-mask").decode("ascii"),
            }
        ],
    }
    opener = FakeOpener(FakeResponse(json.dumps(response_body).encode("utf-8")))

    result = module.segment(
        image_path,
        "doctor",
        output_dir,
        base_url="http://server:8866",
        confidence_threshold=0.42,
        opener=opener,
    )

    request = opener.requests[0]["request"]
    body = request.data
    assert result == response_body
    assert (output_dir / "mask_00.png").read_bytes() == b"fake-mask"
    assert request.full_url == "http://server:8866/v1/images/segments"
    assert request.headers["Authorization"] == "Bearer serverfactory-token"
    assert request.headers["Content-type"].startswith("multipart/form-data; boundary=")
    assert b'name="model"' in body
    assert b"sam3-image" in body
    assert b'name="prompt"' in body
    assert b"doctor" in body
    assert b'name="confidence_threshold"' in body
    assert b"0.42" in body
    assert b'name="file"; filename="input.png"' in body
    assert b"fake-image" in body


def test_sam3_image_client_cli_passes_arguments(monkeypatch, tmp_path: Path) -> None:
    module = load_client_module()
    image_path = tmp_path / "input.png"
    output_dir = tmp_path / "masks"
    calls = []

    def fake_segment(*args, **kwargs):
        calls.append({"args": args, "kwargs": kwargs})
        return {"count": 0, "segments": []}

    monkeypatch.setattr(module, "segment", fake_segment)

    exit_code = module.main(
        [
            "--image",
            str(image_path),
            "--prompt",
            "doctor",
            "--output-dir",
            str(output_dir),
            "--base-url",
            "http://server:8866",
            "--token",
            "abc",
            "--confidence-threshold",
            "0.42",
            "--timeout",
            "12",
        ]
    )

    assert exit_code == 0
    assert calls == [
        {
            "args": (image_path, "doctor", output_dir),
            "kwargs": {
                "base_url": "http://server:8866",
                "token": "abc",
                "confidence_threshold": 0.42,
                "timeout": 12.0,
            },
        }
    ]
