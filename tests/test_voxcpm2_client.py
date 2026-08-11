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

    result = module.generate("到！", output_path, base_url="http://server:8866", opener=opener)

    request = opener.requests[0]["request"]
    payload = json.loads(request.data.decode("utf-8"))
    assert result == output_path
    assert output_path.read_bytes() == b"fake-wav"
    assert request.full_url == "http://server:8866/v1/audio/speech"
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


def test_voxcpm2_client_uploads_reference_audio_as_multipart(tmp_path: Path) -> None:
    module = load_client_module()
    opener = FakeOpener(FakeResponse(b"fake-wav"))
    reference = tmp_path / "reference.wav"
    prompt = tmp_path / "prompt.wav"
    reference.write_bytes(b"fake-reference-wav")
    prompt.write_bytes(b"fake-prompt-wav")

    module.generate(
        "新的目标文本。",
        tmp_path / "out.wav",
        base_url="http://server:8866",
        reference_audio=reference,
        prompt_audio=prompt,
        prompt_text="参考音频逐字稿。",
        voice_instruction="年轻女性，温柔",
        cfg_value=1.7,
        inference_timesteps=12,
        normalize=True,
        denoise=True,
        min_len=4,
        max_len=512,
        retry_badcase=False,
        retry_badcase_max_times=2,
        retry_badcase_ratio_threshold=4.5,
        opener=opener,
    )

    request = opener.requests[0]["request"]
    body = request.data
    assert request.full_url == "http://server:8866/v1/audio/speech/voxcpm2"
    assert request.headers["Content-type"].startswith("multipart/form-data; boundary=")
    assert b'name="model"' in body
    assert b"voxcpm2-tts" in body
    assert b'name="input"' in body
    assert "新的目标文本。".encode("utf-8") in body
    assert b'name="reference_audio"; filename="reference.wav"' in body
    assert b"fake-reference-wav" in body
    assert b'name="prompt_audio"; filename="prompt.wav"' in body
    assert b"fake-prompt-wav" in body
    assert b'name="prompt_text"' in body
    assert "参考音频逐字稿。".encode("utf-8") in body
    assert b'name="voice_instruction"' in body
    assert "年轻女性，温柔".encode("utf-8") in body
    assert b'name="normalize"' in body
    assert b"true" in body
    assert b'name="retry_badcase"' in body
    assert b"false" in body


def test_voxcpm2_default_opener_passes_timeout_as_keyword(monkeypatch) -> None:
    module = load_client_module()
    calls = []

    def fake_urlopen(request, *, timeout):
        calls.append({"request": request, "timeout": timeout})
        return FakeResponse(b"fake-wav")

    monkeypatch.setattr(module, "urlopen", fake_urlopen)
    request = module.Request("http://127.0.0.1:8866/v1/audio/speech")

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
            "http://server:8866",
            "--token",
            "abc",
            "--cfg-value",
            "1.5",
            "--inference-timesteps",
            "6",
            "--reference-audio",
            str(tmp_path / "reference.wav"),
            "--prompt-audio",
            str(tmp_path / "prompt.wav"),
            "--prompt-text",
            "参考音频逐字稿。",
            "--voice-instruction",
            "年轻女性，温柔",
            "--normalize",
            "--denoise",
            "--min-len",
            "4",
            "--max-len",
            "512",
            "--no-retry-badcase",
            "--retry-badcase-max-times",
            "2",
            "--retry-badcase-ratio-threshold",
            "4.5",
            "--timeout",
            "12",
        ]
    )

    assert exit_code == 0
    assert calls == [
        {
            "args": ("到！", output_path),
            "kwargs": {
                "base_url": "http://server:8866",
                "token": "abc",
                "cfg_value": 1.5,
                "inference_timesteps": 6,
                "reference_audio": tmp_path / "reference.wav",
                "prompt_audio": tmp_path / "prompt.wav",
                "prompt_text": "参考音频逐字稿。",
                "voice_instruction": "年轻女性，温柔",
                "normalize": True,
                "denoise": True,
                "min_len": 4,
                "max_len": 512,
                "retry_badcase": False,
                "retry_badcase_max_times": 2,
                "retry_badcase_ratio_threshold": 4.5,
                "timeout": 12.0,
            },
        }
    ]
