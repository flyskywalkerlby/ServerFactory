from __future__ import annotations

import json
import mimetypes
import uuid
from pathlib import Path
from typing import Any, Callable
from urllib.error import HTTPError
from urllib.request import Request, urlopen


DEFAULT_BASE_URL = "http://127.0.0.1:8000"
DEFAULT_TOKEN = "serverfactory-token"
DEFAULT_TTS_MODEL = "voxcpm2-tts"
DEFAULT_ASR_MODEL = "faster-whisper-large-v3"


class ServerFactoryError(RuntimeError):
    pass


class ServerFactoryClient:
    def __init__(
        self,
        base_url: str = DEFAULT_BASE_URL,
        token: str = DEFAULT_TOKEN,
        timeout: float = 300.0,
        opener: Callable[[Request, float], Any] | None = None,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.token = token
        self.timeout = timeout
        self._opener = opener or _default_open

    def health(self) -> dict[str, Any]:
        return self._request_json("GET", "/health", auth=False)

    def models(self) -> dict[str, Any]:
        return self._request_json("GET", "/v1/models")

    def model_health(self, model: str) -> dict[str, Any]:
        return self._request_json("GET", f"/v1/models/{model}/health")

    def tts(
        self,
        text: str,
        output_path: str | Path,
        *,
        model: str = DEFAULT_TTS_MODEL,
        response_format: str = "wav",
        cfg_value: float | None = None,
        inference_timesteps: int | None = None,
    ) -> Path:
        payload: dict[str, Any] = {
            "model": model,
            "input": text,
            "response_format": response_format,
        }
        if cfg_value is not None:
            payload["cfg_value"] = cfg_value
        if inference_timesteps is not None:
            payload["inference_timesteps"] = inference_timesteps

        audio = self._request_bytes(
            "POST",
            "/v1/audio/speech",
            body=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            content_type="application/json",
        )
        path = Path(output_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(audio)
        return path

    def asr(
        self,
        audio_path: str | Path,
        *,
        model: str = DEFAULT_ASR_MODEL,
        language: str | None = "zh",
        beam_size: int | None = None,
    ) -> dict[str, Any]:
        fields: dict[str, str] = {"model": model}
        if language is not None:
            fields["language"] = language
        if beam_size is not None:
            fields["beam_size"] = str(beam_size)

        body, content_type = _multipart_body(fields, "file", Path(audio_path))
        return self._request_json(
            "POST",
            "/v1/audio/transcriptions",
            body=body,
            content_type=content_type,
        )

    def _request_json(
        self,
        method: str,
        path: str,
        *,
        body: bytes | None = None,
        content_type: str | None = None,
        auth: bool = True,
    ) -> dict[str, Any]:
        data = self._request_bytes(method, path, body=body, content_type=content_type, auth=auth)
        return json.loads(data.decode("utf-8"))

    def _request_bytes(
        self,
        method: str,
        path: str,
        *,
        body: bytes | None = None,
        content_type: str | None = None,
        auth: bool = True,
    ) -> bytes:
        headers: dict[str, str] = {}
        if auth:
            headers["Authorization"] = f"Bearer {self.token}"
        if content_type is not None:
            headers["Content-Type"] = content_type

        request = Request(
            f"{self.base_url}{path}",
            data=body,
            headers=headers,
            method=method,
        )
        try:
            with self._opener(request, self.timeout) as response:
                return response.read()
        except HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")
            raise ServerFactoryError(f"HTTP {exc.code}: {detail}") from exc


def _multipart_body(fields: dict[str, str], file_field: str, file_path: Path) -> tuple[bytes, str]:
    boundary = f"serverfactory-{uuid.uuid4().hex}"
    lines: list[bytes] = []

    for name, value in fields.items():
        lines.extend(
            [
                f"--{boundary}".encode("utf-8"),
                f'Content-Disposition: form-data; name="{name}"'.encode("utf-8"),
                b"",
                value.encode("utf-8"),
            ]
        )

    filename = file_path.name
    content_type = mimetypes.guess_type(filename)[0] or "application/octet-stream"
    lines.extend(
        [
            f"--{boundary}".encode("utf-8"),
            (
                f'Content-Disposition: form-data; name="{file_field}"; '
                f'filename="{filename}"'
            ).encode("utf-8"),
            f"Content-Type: {content_type}".encode("utf-8"),
            b"",
            file_path.read_bytes(),
            f"--{boundary}--".encode("utf-8"),
            b"",
        ]
    )
    return b"\r\n".join(lines), f"multipart/form-data; boundary={boundary}"


def _default_open(request: Request, timeout: float) -> Any:
    return urlopen(request, timeout=timeout)


if __name__ == "__main__":
    client = ServerFactoryClient()
    print(client.health())
    print(client.models())
