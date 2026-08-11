from __future__ import annotations

import argparse
import json
import mimetypes
import uuid
from pathlib import Path
from collections.abc import Sequence
from typing import Any, Callable
from urllib.error import HTTPError
from urllib.request import Request, urlopen


"""
VoxCPM2 client for ServerFactory.

Copy this single file to a downstream project and call it directly:

    python voxcpm2-tts.py --text "到！这是语音合成测试。" --output out.wav --base-url http://127.0.0.1:8866

Or call generate(...) from code if you load/rename this file as a normal Python module.
"""


BASE_URL = "http://127.0.0.1:8866"
TOKEN = "serverfactory-token"
MODEL = "voxcpm2-tts"


class VoxCPM2ClientError(RuntimeError):
    pass


def generate(
    text: str,
    output_path: str | Path,
    *,
    base_url: str = BASE_URL,
    token: str = TOKEN,
    cfg_value: float | None = None,
    inference_timesteps: int | None = None,
    reference_audio: str | Path | None = None,
    prompt_audio: str | Path | None = None,
    prompt_text: str | None = None,
    voice_instruction: str | None = None,
    normalize: bool | None = None,
    denoise: bool | None = None,
    min_len: int | None = None,
    max_len: int | None = None,
    retry_badcase: bool | None = None,
    retry_badcase_max_times: int | None = None,
    retry_badcase_ratio_threshold: float | None = None,
    timeout: float = 300.0,
    opener: Callable[[Request, float], Any] | None = None,
) -> Path:
    payload: dict[str, Any] = {
        "model": MODEL,
        "input": text,
        "response_format": "wav",
    }
    if cfg_value is not None:
        payload["cfg_value"] = cfg_value
    if inference_timesteps is not None:
        payload["inference_timesteps"] = inference_timesteps

    advanced = {
        "prompt_text": prompt_text,
        "voice_instruction": voice_instruction,
        "normalize": normalize,
        "denoise": denoise,
        "min_len": min_len,
        "max_len": max_len,
        "retry_badcase": retry_badcase,
        "retry_badcase_max_times": retry_badcase_max_times,
        "retry_badcase_ratio_threshold": retry_badcase_ratio_threshold,
    }
    if reference_audio is not None or prompt_audio is not None or any(
        value is not None for value in advanced.values()
    ):
        fields = {key: _form_value(value) for key, value in payload.items()}
        for key, value in advanced.items():
            if value is not None:
                fields[key] = _form_value(value)
        body, content_type = _multipart_body(
            fields,
            reference_audio=Path(reference_audio) if reference_audio else None,
            prompt_audio=Path(prompt_audio) if prompt_audio else None,
        )
        request = Request(
            f"{base_url.rstrip('/')}/v1/audio/speech/voxcpm2",
            data=body,
            headers={
                "Authorization": f"Bearer {token}",
                "Content-Type": content_type,
            },
            method="POST",
        )
    else:
        request = Request(
            f"{base_url.rstrip('/')}/v1/audio/speech",
            data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/json",
            },
            method="POST",
        )

    try:
        with (opener or _default_open)(request, timeout) as response:
            audio = response.read()
    except HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise VoxCPM2ClientError(f"HTTP {exc.code}: {detail}") from exc

    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(audio)
    return path


def _multipart_body(
    fields: dict[str, str],
    *,
    reference_audio: Path | None = None,
    prompt_audio: Path | None = None,
) -> tuple[bytes, str]:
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
    if reference_audio is not None:
        _append_file(lines, boundary, "reference_audio", reference_audio)
    if prompt_audio is not None:
        _append_file(lines, boundary, "prompt_audio", prompt_audio)
    lines.extend([f"--{boundary}--".encode("utf-8"), b""])
    return b"\r\n".join(lines), f"multipart/form-data; boundary={boundary}"


def _append_file(lines: list[bytes], boundary: str, field: str, path: Path) -> None:
    content_type = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
    lines.extend(
        [
            f"--{boundary}".encode("utf-8"),
            (
                f'Content-Disposition: form-data; name="{field}"; filename="{path.name}"'
            ).encode("utf-8"),
            f"Content-Type: {content_type}".encode("utf-8"),
            b"",
            path.read_bytes(),
        ]
    )


def _form_value(value: object) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    return str(value)


def _default_open(request: Request, timeout: float) -> Any:
    return urlopen(request, timeout=timeout)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Generate WAV audio with ServerFactory VoxCPM2.")
    parser.add_argument("--text", required=True, help="Text to synthesize.")
    parser.add_argument("--output", required=True, type=Path, help="Output WAV path.")
    parser.add_argument("--base-url", default=BASE_URL, help="ServerFactory base URL.")
    parser.add_argument("--token", default=TOKEN, help="Bearer token.")
    parser.add_argument("--cfg-value", type=float, default=None, help="Optional VoxCPM2 cfg_value.")
    parser.add_argument(
        "--inference-timesteps",
        type=int,
        default=None,
        help="Optional VoxCPM2 inference_timesteps.",
    )
    parser.add_argument("--reference-audio", type=Path, default=None, help="Optional reference audio file to upload for voice cloning.")
    parser.add_argument("--prompt-audio", type=Path, default=None, help="Optional prompt audio file to upload; requires --prompt-text.")
    parser.add_argument("--prompt-text", default=None, help="Transcript text for --prompt-audio.")
    parser.add_argument("--voice-instruction", default=None, help="Optional voice/style instruction prepended as (...).")
    parser.add_argument("--normalize", action="store_true", help="Enable VoxCPM2 text normalization.")
    parser.add_argument("--denoise", action="store_true", help="Denoise prompt/reference audio when denoiser is loaded.")
    parser.add_argument("--min-len", type=int, default=None, help="Optional VoxCPM2 min_len.")
    parser.add_argument("--max-len", type=int, default=None, help="Optional VoxCPM2 max_len.")
    parser.add_argument("--no-retry-badcase", action="store_true", help="Disable VoxCPM2 badcase retry.")
    parser.add_argument("--retry-badcase-max-times", type=int, default=None, help="Optional badcase retry count.")
    parser.add_argument("--retry-badcase-ratio-threshold", type=float, default=None, help="Optional badcase ratio threshold.")
    parser.add_argument("--timeout", type=float, default=300.0, help="Request timeout in seconds.")
    args = parser.parse_args(argv)

    path = generate(
        args.text,
        args.output,
        base_url=args.base_url,
        token=args.token,
        cfg_value=args.cfg_value,
        inference_timesteps=args.inference_timesteps,
        reference_audio=args.reference_audio,
        prompt_audio=args.prompt_audio,
        prompt_text=args.prompt_text,
        voice_instruction=args.voice_instruction,
        normalize=True if args.normalize else None,
        denoise=True if args.denoise else None,
        min_len=args.min_len,
        max_len=args.max_len,
        retry_badcase=False if args.no_retry_badcase else None,
        retry_badcase_max_times=args.retry_badcase_max_times,
        retry_badcase_ratio_threshold=args.retry_badcase_ratio_threshold,
        timeout=args.timeout,
    )
    print(f"wrote {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
