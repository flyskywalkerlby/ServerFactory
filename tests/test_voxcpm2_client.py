from __future__ import annotations

import importlib.util
import json
from pathlib import Path


def load_client_module():
    client_path = Path(__file__).resolve().parents[1] / "clients" / "voxcpm2-tts.py"
    spec = importlib.util.spec_from_file_location("voxcpm2_tts_client", client_path)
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


def test_voxcpm2_client_generates_wav_with_default_token(tmp_path: Path) -> None:
    module = load_client_module()
    opener = FakeOpener(FakeResponse(b"fake-wav"))
    output_path = tmp_path / "out.wav"

    result = module.generate("到！", output_path, base_url="http://server:8000", opener=opener)

    request = opener.requests[0]["request"]
    payload = json.loads(request.data.decode("utf-8"))
    assert result == output_path
    assert output_path.read_bytes() == b"fake-wav"
    assert request.full_url == "http://server:8000/v1/audio/speech"
    assert request.headers["Authorization"] == "Bearer serverfactory-token"
    assert request.headers["Content-type"] == "application/json"
    assert payload == {
        "model": "voxcpm2-tts",
        "input": "到！",
        "response_format": "wav",
    }


def test_voxcpm2_client_passes_optional_generation_params(tmp_path: Path) -> None:
    module = load_client_module()
    opener = FakeOpener(FakeResponse(b"fake-wav"))

    module.generate(
        "到！",
        tmp_path / "out.wav",
        cfg_value=1.5,
        inference_timesteps=6,
        opener=opener,
    )

    request = opener.requests[0]["request"]
    payload = json.loads(request.data.decode("utf-8"))
    assert payload["cfg_value"] == 1.5
    assert payload["inference_timesteps"] == 6


def test_voxcpm2_default_opener_passes_timeout_as_keyword(monkeypatch) -> None:
    module = load_client_module()
    calls = []

    def fake_urlopen(request, *, timeout):
        calls.append({"request": request, "timeout": timeout})
        return FakeResponse(b"fake-wav")

    monkeypatch.setattr(module, "urlopen", fake_urlopen)
    request = module.Request("http://127.0.0.1:8000/v1/audio/speech")

    with module._default_open(request, 12.0) as response:
        assert response.read() == b"fake-wav"

    assert calls == [{"request": request, "timeout": 12.0}]


def test_voxcpm2_client_cli_passes_arguments(monkeypatch, tmp_path: Path) -> None:
    module = load_client_module()
    calls = []
    output_path = tmp_path / "cli.wav"

    def fake_generate(*args, **kwargs):
        calls.append({"args": args, "kwargs": kwargs})
        return output_path

    monkeypatch.setattr(module, "generate", fake_generate)

    exit_code = module.main(
        [
            "--text",
            "到！",
            "--output",
            str(output_path),
            "--base-url",
            "http://server:8000",
            "--token",
            "abc",
            "--cfg-value",
            "1.5",
            "--inference-timesteps",
            "6",
            "--timeout",
            "12",
        ]
    )

    assert exit_code == 0
    assert calls == [
        {
            "args": ("到！", output_path),
            "kwargs": {
                "base_url": "http://server:8000",
                "token": "abc",
                "cfg_value": 1.5,
                "inference_timesteps": 6,
                "timeout": 12.0,
            },
        }
    ]
