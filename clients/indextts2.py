from __future__ import annotations

import argparse
import json
from collections.abc import Sequence
from pathlib import Path
from typing import Any, Callable
from urllib.error import HTTPError
from urllib.request import Request, urlopen


"""
IndexTTS2 client for ServerFactory.

Copy this single file to a downstream project and call it directly:

    python indextts2.py --text "到！这是语音合成测试。" --prompt-wav /path/ref.wav --output out.wav --base-url http://127.0.0.1:8866

Or call generate(...) from code if you load/rename this file as a normal Python module.
"""


BASE_URL = "http://127.0.0.1:8866"
TOKEN = "serverfactory-token"
MODEL = "indextts2"


class IndexTTS2ClientError(RuntimeError):
    pass


def generate(
    text: str,
    prompt_wav: str,
    output_path: str | Path,
    *,
    base_url: str = BASE_URL,
    token: str = TOKEN,
    emo_vector: list[float] | None = None,
    emo_alpha: float | None = None,
    use_emo_text: bool = False,
    emo_text: str | None = None,
    max_text_tokens_per_segment: int | None = None,
    timeout: float = 300.0,
    opener: Callable[[Request, float], Any] | None = None,
) -> Path:
    payload: dict[str, Any] = {
        "model": MODEL,
        "input": text,
        "response_format": "wav",
        "prompt_wav": prompt_wav,
    }
    if emo_vector is not None:
        payload["emo_vector"] = emo_vector
    if emo_alpha is not None:
        payload["emo_alpha"] = emo_alpha
    if use_emo_text:
        payload["use_emo_text"] = True
    if emo_text is not None:
        payload["emo_text"] = emo_text
    if max_text_tokens_per_segment is not None:
        payload["max_text_tokens_per_segment"] = max_text_tokens_per_segment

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
        raise IndexTTS2ClientError(f"HTTP {exc.code}: {detail}") from exc

    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(audio)
    return path


def _default_open(request: Request, timeout: float) -> Any:
    return urlopen(request, timeout=timeout)


def parse_emo_vector(value: str | None) -> list[float] | None:
    if value is None or value.strip() == "":
        return None
    try:
        vector = [float(item.strip()) for item in value.split(",")]
    except ValueError as exc:
        raise argparse.ArgumentTypeError("emo-vector must be comma-separated numbers") from exc
    if len(vector) != 8:
        raise argparse.ArgumentTypeError("emo-vector must contain exactly 8 numbers")
    return vector


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Generate WAV audio with ServerFactory IndexTTS2.")
    parser.add_argument("--text", required=True, help="Text to synthesize.")
    parser.add_argument("--prompt-wav", required=True, help="Reference speaker WAV path on the server.")
    parser.add_argument("--output", required=True, type=Path, help="Output WAV path.")
    parser.add_argument("--base-url", default=BASE_URL, help="ServerFactory base URL.")
    parser.add_argument("--token", default=TOKEN, help="Bearer token.")
    parser.add_argument(
        "--emo-vector",
        type=parse_emo_vector,
        default=None,
        help="Optional 8-number emotion vector, comma-separated. Example: 0,0,0,0,0,0,0,0.9",
    )
    parser.add_argument("--emo-alpha", type=float, default=None, help="Optional emotion blend strength.")
    parser.add_argument("--use-emo-text", action="store_true", help="Use emotion text control.")
    parser.add_argument("--emo-text", default=None, help="Optional emotion text prompt.")
    parser.add_argument(
        "--max-text-tokens-per-segment",
        type=int,
        default=None,
        help="Optional max text tokens per synthesis segment.",
    )
    parser.add_argument("--timeout", type=float, default=300.0, help="Request timeout in seconds.")
    args = parser.parse_args(argv)

    path = generate(
        args.text,
        args.prompt_wav,
        args.output,
        base_url=args.base_url,
        token=args.token,
        emo_vector=args.emo_vector,
        emo_alpha=args.emo_alpha,
        use_emo_text=args.use_emo_text,
        emo_text=args.emo_text,
        max_text_tokens_per_segment=args.max_text_tokens_per_segment,
        timeout=args.timeout,
    )
    print(f"wrote {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
