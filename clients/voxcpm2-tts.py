from __future__ import annotations

import argparse
import json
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
    parser.add_argument("--timeout", type=float, default=300.0, help="Request timeout in seconds.")
    args = parser.parse_args(argv)

    path = generate(
        args.text,
        args.output,
        base_url=args.base_url,
        token=args.token,
        cfg_value=args.cfg_value,
        inference_timesteps=args.inference_timesteps,
        timeout=args.timeout,
    )
    print(f"wrote {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
