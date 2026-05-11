from __future__ import annotations

import json
from pathlib import Path

from clients.python import serverfactory_client
from clients.python.serverfactory_client import DEFAULT_TOKEN, ServerFactoryClient


class FakeResponse:
    def __init__(self, body: bytes, content_type: str = "application/json") -> None:
        self._body = body
        self.headers = {"content-type": content_type}
        self.status = 200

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


def test_client_uses_default_token_for_model_requests() -> None:
    opener = FakeOpener(FakeResponse(b'{"data":[]}'))
    client = ServerFactoryClient(opener=opener)

    assert client.models() == {"data": []}

    request = opener.requests[0]["request"]
    assert request.full_url == "http://127.0.0.1:8000/v1/models"
    assert request.headers["Authorization"] == f"Bearer {DEFAULT_TOKEN}"


def test_client_writes_tts_audio_to_output_path(tmp_path: Path) -> None:
    opener = FakeOpener(FakeResponse(b"fake-wav", content_type="audio/wav"))
    client = ServerFactoryClient(base_url="http://server:8000", token="abc", opener=opener)
    output_path = tmp_path / "tts.wav"

    result = client.tts("到！", output_path)

    request = opener.requests[0]["request"]
    payload = json.loads(request.data.decode("utf-8"))
    assert result == output_path
    assert output_path.read_bytes() == b"fake-wav"
    assert request.full_url == "http://server:8000/v1/audio/speech"
    assert request.headers["Authorization"] == "Bearer abc"
    assert request.headers["Content-type"] == "application/json"
    assert payload == {
        "model": "voxcpm2-tts",
        "input": "到！",
        "response_format": "wav",
    }


def test_client_sends_asr_multipart_request(tmp_path: Path) -> None:
    audio_path = tmp_path / "sample.wav"
    audio_path.write_bytes(b"audio-bytes")
    opener = FakeOpener(FakeResponse(b'{"text":"hello"}'))
    client = ServerFactoryClient(token="abc", opener=opener)

    assert client.asr(audio_path, language="en", beam_size=3) == {"text": "hello"}

    request = opener.requests[0]["request"]
    body = request.data
    assert request.full_url == "http://127.0.0.1:8000/v1/audio/transcriptions"
    assert request.headers["Authorization"] == "Bearer abc"
    assert request.headers["Content-type"].startswith("multipart/form-data; boundary=")
    assert b'name="model"' in body
    assert b"faster-whisper-large-v3" in body
    assert b'name="language"' in body
    assert b"en" in body
    assert b'name="beam_size"' in body
    assert b"3" in body
    assert b'name="file"; filename="sample.wav"' in body
    assert b"audio-bytes" in body


def test_default_opener_passes_timeout_as_keyword(monkeypatch) -> None:
    calls = []

    def fake_urlopen(request, *, timeout):
        calls.append({"request": request, "timeout": timeout})
        return FakeResponse(b'{"ok":true}')

    monkeypatch.setattr(serverfactory_client, "urlopen", fake_urlopen)
    request = serverfactory_client.Request("http://127.0.0.1:8000/health")

    with serverfactory_client._default_open(request, 12.0) as response:
        assert response.read() == b'{"ok":true}'

    assert calls == [{"request": request, "timeout": 12.0}]
