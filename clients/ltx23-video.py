from __future__ import annotations

import argparse
import base64
import json
import mimetypes
import uuid
from collections.abc import Sequence
from pathlib import Path
from typing import Any, Callable
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen


"""
LTX2.3 video client for ServerFactory.

Copy this single file to a downstream project and call it directly:

    python ltx23-video.py --prompt "cinematic shrine video" --output-dir outputs --base-url http://127.0.0.1:8866
    python ltx23-video.py --prompt "cinematic i2v" --image start.png --image end.png --image-frames 0,88 --output-dir outputs

The client writes returned videos into output-dir and saves the full response as run_manifest.json.
"""


BASE_URL = "http://127.0.0.1:8866"
TOKEN = "serverfactory-token"
MODEL = "ltx23-video"


class LTX23VideoClientError(RuntimeError):
    pass


def generate(
    positive_prompt: str,
    output_dir: str | Path,
    *,
    base_url: str = BASE_URL,
    token: str = TOKEN,
    negative_prompt: str | None = None,
    seconds: int | None = None,
    frames: int | None = None,
    fps: float | None = None,
    width: int | None = None,
    height: int | None = None,
    seed: int | None = None,
    steps: int | None = None,
    filename_prefix: str | None = None,
    images: Sequence[str | Path] | str | Path | None = None,
    image_frames: Sequence[int] | None = None,
    image_strengths: Sequence[float] | None = None,
    return_files: bool = True,
    timeout: float | None = None,
    request_timeout: float = 7200.0,
    opener: Callable[[Request, float], Any] | None = None,
) -> dict[str, Any]:
    output_dir = Path(output_dir)
    fields: dict[str, str] = {
        "model": MODEL,
        "positive_prompt": positive_prompt,
        "return_files": "true" if return_files else "false",
    }
    optional = {
        "negative_prompt": negative_prompt,
        "seconds": seconds,
        "frames": frames,
        "fps": fps,
        "width": width,
        "height": height,
        "seed": seed,
        "steps": steps,
        "filename_prefix": filename_prefix,
        "timeout": timeout,
    }
    for key, value in optional.items():
        if value is not None:
            fields[key] = str(value)

    image_paths = _normalize_images(images)
    if image_frames is not None:
        if len(image_frames) != len(image_paths):
            raise ValueError("image_frames count must match images count")
        fields["image_frames"] = ",".join(str(int(value)) for value in image_frames)
    if image_strengths is not None:
        if len(image_strengths) != len(image_paths):
            raise ValueError("image_strengths count must match images count")
        fields["image_strengths"] = ",".join(str(float(value)) for value in image_strengths)

    if image_paths:
        data, content_type = _multipart_body(fields, image_paths)
    else:
        data = urlencode(fields).encode("utf-8")
        content_type = "application/x-www-form-urlencoded"
    request = Request(
        f"{base_url.rstrip('/')}/v1/videos/generations",
        data=data,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": content_type,
        },
        method="POST",
    )

    try:
        with (opener or _default_open)(request, request_timeout) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise LTX23VideoClientError(f"HTTP {exc.code}: {detail}") from exc

    _write_outputs(payload, output_dir)
    return payload


def _normalize_images(images: Sequence[str | Path] | str | Path | None) -> list[Path]:
    if images is None:
        return []
    if isinstance(images, (str, Path)):
        return [Path(images)]
    return [Path(image) for image in images]


def _multipart_body(fields: dict[str, str], images: list[Path]) -> tuple[bytes, str]:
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

    for image in images:
        content_type = mimetypes.guess_type(image.name)[0] or "application/octet-stream"
        lines.extend(
            [
                f"--{boundary}".encode("utf-8"),
                (
                    f'Content-Disposition: form-data; name="images"; filename="{image.name}"'
                ).encode("utf-8"),
                f"Content-Type: {content_type}".encode("utf-8"),
                b"",
                image.read_bytes(),
            ]
        )
    lines.extend([f"--{boundary}--".encode("utf-8"), b""])
    return b"\r\n".join(lines), f"multipart/form-data; boundary={boundary}"


def _write_outputs(payload: dict[str, Any], output_dir: Path) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    for index, item in enumerate(payload.get("outputs", [])):
        encoded = item.get("content_base64")
        if not encoded:
            continue
        filename = Path(str(item.get("filename") or f"output_{index:02d}.mp4")).name
        (output_dir / filename).write_bytes(base64.b64decode(encoded))
    (output_dir / "run_manifest.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def _default_open(request: Request, timeout: float) -> Any:
    return urlopen(request, timeout=timeout)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Generate a video with ServerFactory LTX2.3.")
    parser.add_argument("--prompt", required=True, help="Positive prompt text sent to LTX2.3.")
    parser.add_argument(
        "--output-dir",
        required=True,
        type=Path,
        help="Directory for returned videos and run_manifest.json.",
    )
    parser.add_argument("--base-url", default=BASE_URL, help="ServerFactory base URL.")
    parser.add_argument("--token", default=TOKEN, help="Bearer token.")
    parser.add_argument("--negative-prompt", default=None, help="Optional negative prompt.")
    parser.add_argument("--seconds", type=int, default=None, help="Video duration in seconds.")
    parser.add_argument(
        "--frames",
        type=int,
        default=None,
        help="Exact frame count. LTX requires 8n+1, for example 89.",
    )
    parser.add_argument("--fps", type=float, default=None, help="Video FPS.")
    parser.add_argument("--width", type=int, default=None, help="Output width.")
    parser.add_argument("--height", type=int, default=None, help="Output height.")
    parser.add_argument("--seed", type=int, default=None, help="Generation seed.")
    parser.add_argument("--steps", type=int, default=None, help="Sampling steps.")
    parser.add_argument(
        "--filename-prefix",
        default=None,
        help="ComfyUI VideoCombine filename prefix.",
    )
    parser.add_argument(
        "--image",
        action="append",
        type=Path,
        default=None,
        help="Optional input image. Repeat up to five times for keyframe conditioning.",
    )
    parser.add_argument(
        "--image-frames",
        default=None,
        help="Comma-separated frame indices for --image files, for example 0,88.",
    )
    parser.add_argument(
        "--image-strengths",
        default=None,
        help="Comma-separated strengths for --image files, for example 1.0,0.75.",
    )
    parser.add_argument(
        "--no-return-files",
        action="store_true",
        help="Return only ComfyUI output metadata, without base64 video payloads.",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=None,
        help="LTX2.3 generation timeout in seconds. Defaults to server config.",
    )
    parser.add_argument(
        "--request-timeout",
        type=float,
        default=7200.0,
        help="HTTP request timeout in seconds.",
    )
    args = parser.parse_args(argv)

    payload = generate(
        args.prompt,
        args.output_dir,
        base_url=args.base_url,
        token=args.token,
        negative_prompt=args.negative_prompt,
        seconds=args.seconds,
        frames=args.frames,
        fps=args.fps,
        width=args.width,
        height=args.height,
        seed=args.seed,
        steps=args.steps,
        filename_prefix=args.filename_prefix,
        images=args.image,
        image_frames=_parse_int_csv(args.image_frames),
        image_strengths=_parse_float_csv(args.image_strengths),
        return_files=not args.no_return_files,
        timeout=args.timeout,
        request_timeout=args.request_timeout,
    )
    print(f"prompt_id={payload.get('prompt_id')}")
    print(f"status={payload.get('status', {}).get('status_str', 'unknown')}")
    print(f"outputs={len(payload.get('outputs', []))}")
    return 0


def _parse_int_csv(value: str | None) -> list[int] | None:
    if value is None or not value.strip():
        return None
    return [int(item) for item in _csv_items(value)]


def _parse_float_csv(value: str | None) -> list[float] | None:
    if value is None or not value.strip():
        return None
    return [float(item) for item in _csv_items(value)]


def _csv_items(value: str) -> list[str]:
    items = [item.strip() for item in value.split(",") if item.strip()]
    if not items:
        raise ValueError("comma-separated list must not be empty")
    return items


if __name__ == "__main__":
    raise SystemExit(main())
