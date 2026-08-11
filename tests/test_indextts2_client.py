from __future__ import annotations

import importlib.util
import json
from pathlib import Path


def load_client_module():
    client_path = Path(__file__).resolve().parents[1] / "clients" / "indextts2.py"
    spec = importlib.util.spec_from_file_location("indextts2_client", client_path)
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


def test_indextts2_client_generates_wav_with_default_token(tmp_path: Path) -> None:
    module = load_client_module()
    opener = FakeOpener(FakeResponse(b"fake-index-wav"))
    output_path = tmp_path / "out.wav"

    result = module.generate(
        "到！",
        "/tmp/prompt.wav",
        output_path,
        base_url="http://server:8866",
        opener=opener,
    )

    request = opener.requests[0]["request"]
    payload = json.loads(request.data.decode("utf-8"))
    assert result == output_path
    assert output_path.read_bytes() == b"fake-index-wav"
    assert request.full_url == "http://server:8866/v1/audio/speech"
    assert request.headers["Authorization"] == "Bearer serverfactory-token"
    assert request.headers["Content-type"] == "application/json"
    assert payload == {
        "model": "indextts2",
        "input": "到！",
        "response_format": "wav",
        "prompt_wav": "/tmp/prompt.wav",
    }


def test_indextts2_client_passes_optional_generation_params(tmp_path: Path) -> None:
    module = load_client_module()
    opener = FakeOpener(FakeResponse(b"fake-index-wav"))

    module.generate(
        "到！",
        "/tmp/prompt.wav",
        tmp_path / "out.wav",
        emo_vector=[0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.9],
        emo_alpha=0.7,
        use_emo_text=True,
        emo_text="请开心地说。",
        max_text_tokens_per_segment=88,
        opener=opener,
    )

    request = opener.requests[0]["request"]
    payload = json.loads(request.data.decode("utf-8"))
    assert payload["emo_vector"] == [0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.9]
    assert payload["emo_alpha"] == 0.7
    assert payload["use_emo_text"] is True
    assert payload["emo_text"] == "请开心地说。"
    assert payload["max_text_tokens_per_segment"] == 88


def test_indextts2_client_uploads_prompt_audio_as_multipart(tmp_path: Path) -> None:
    module = load_client_module()
    opener = FakeOpener(FakeResponse(b"fake-index-wav"))
    prompt_audio = tmp_path / "prompt.wav"
    prompt_audio.write_bytes(b"fake-index-prompt-wav")

    module.generate(
        "到！",
        None,
        tmp_path / "out.wav",
        base_url="http://server:8866",
        prompt_audio=prompt_audio,
        emo_vector=[0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.9],
        emo_alpha=0.7,
        use_emo_text=True,
        emo_text="请开心地说。",
        max_text_tokens_per_segment=88,
        opener=opener,
    )

    request = opener.requests[0]["request"]
    body = request.data
    assert request.full_url == "http://server:8866/v1/audio/speech/indextts2"
    assert request.headers["Content-type"].startswith("multipart/form-data; boundary=")
    assert b'name="model"' in body
    assert b"indextts2" in body
    assert b'name="input"' in body
    assert "到！".encode("utf-8") in body
    assert b'name="prompt_audio"; filename="prompt.wav"' in body
    assert b"fake-index-prompt-wav" in body
    assert b'name="emo_vector"' in body
    assert b"0.0,0.0,0.0,0.0,0.0,0.0,0.0,0.9" in body
    assert b'name="use_emo_text"' in body
    assert b"true" in body


def test_indextts2_client_upload_api_uses_simple_output_second_argument(tmp_path: Path) -> None:
    module = load_client_module()
    opener = FakeOpener(FakeResponse(b"fake-index-wav"))
    prompt_audio = tmp_path / "prompt.wav"
    prompt_audio.write_bytes(b"fake-index-prompt-wav")
    emo_audio = tmp_path / "emo.wav"
    emo_audio.write_bytes(b"fake-index-emo-wav")
    output_path = tmp_path / "out.wav"

    result = module.generate(
        "到！",
        output_path,
        base_url="http://server:8866",
        prompt_audio=prompt_audio,
        emo_audio=emo_audio,
        emotion="calm",
        delivery="urgent",
        intensity="high",
        use_random=True,
        interval_silence=180,
        top_p=0.9,
        opener=opener,
    )

    request = opener.requests[0]["request"]
    body = request.data
    assert result == output_path
    assert request.full_url == "http://server:8866/v1/audio/speech/indextts2"
    assert b'name="prompt_audio"; filename="prompt.wav"' in body
    assert b'name="emo_audio"; filename="emo.wav"' in body
    assert b'name="emotion"' in body
    assert b"calm" in body
    assert b'name="delivery"' in body
    assert b"urgent" in body
    assert b'name="intensity"' in body
    assert b"high" in body
    assert b'name="use_random"' in body
    assert b"true" in body
    assert b'name="interval_silence"' in body
    assert b"180" in body
    assert b'name="top_p"' in body
    assert b"0.9" in body


def test_indextts2_client_cli_passes_arguments(monkeypatch, tmp_path: Path) -> None:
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
            "--prompt-wav",
            "/tmp/prompt.wav",
            "--output",
            str(output_path),
            "--base-url",
            "http://server:8866",
            "--token",
            "abc",
            "--emo-vector",
            "0,0,0,0,0,0,0,0.9",
            "--emo-alpha",
            "0.7",
            "--use-emo-text",
            "--emo-text",
            "请开心地说。",
            "--max-text-tokens-per-segment",
            "88",
            "--timeout",
            "12",
        ]
    )

    assert exit_code == 0
    assert calls[0]["args"] == ("到！", output_path)
    assert calls[0]["kwargs"]["base_url"] == "http://server:8866"
    assert calls[0]["kwargs"]["token"] == "abc"
    assert calls[0]["kwargs"]["prompt_audio"] is None
    assert calls[0]["kwargs"]["prompt_wav"] == "/tmp/prompt.wav"
    assert calls[0]["kwargs"]["emo_vector"] == [0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.9]
    assert calls[0]["kwargs"]["emo_alpha"] == 0.7
    assert calls[0]["kwargs"]["use_emo_text"] is True
    assert calls[0]["kwargs"]["emo_text"] == "请开心地说。"
    assert calls[0]["kwargs"]["max_text_tokens_per_segment"] == 88
    assert calls[0]["kwargs"]["timeout"] == 12.0


def test_indextts2_client_cli_accepts_prompt_audio(monkeypatch, tmp_path: Path) -> None:
    module = load_client_module()
    calls = []
    output_path = tmp_path / "cli.wav"
    prompt_audio = tmp_path / "prompt.wav"

    def fake_generate(*args, **kwargs):
        calls.append({"args": args, "kwargs": kwargs})
        return output_path

    monkeypatch.setattr(module, "generate", fake_generate)

    exit_code = module.main(
        [
            "--text",
            "到！",
            "--prompt-audio",
            str(prompt_audio),
            "--output",
            str(output_path),
        ]
    )

    assert exit_code == 0
    assert calls[0]["args"] == ("到！", output_path)
    assert calls[0]["kwargs"]["base_url"] == "http://127.0.0.1:8866"
    assert calls[0]["kwargs"]["token"] == "serverfactory-token"
    assert calls[0]["kwargs"]["prompt_audio"] == prompt_audio
    assert calls[0]["kwargs"]["prompt_wav"] is None
    assert calls[0]["kwargs"]["emo_vector"] is None
    assert calls[0]["kwargs"]["emo_alpha"] is None
    assert calls[0]["kwargs"]["use_emo_text"] is False
    assert calls[0]["kwargs"]["emo_text"] is None
    assert calls[0]["kwargs"]["max_text_tokens_per_segment"] is None
    assert calls[0]["kwargs"]["timeout"] == 300.0
