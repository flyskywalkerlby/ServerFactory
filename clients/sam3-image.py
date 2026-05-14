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
from urllib.request import Request, urlopen


"""
SAM3 image segmentation client for ServerFactory.

Copy this single file to a downstream project and call it directly:

    python sam3-image.py --image input.png --prompt "person on the right" --output-dir masks --base-url http://127.0.0.1:8000

The client writes returned masks to output-dir/mask_XX.png and prints segment metadata.
"""


BASE_URL = "http://127.0.0.1:8000"
TOKEN = "serverfactory-token"
MODEL = "sam3-image"


class Sam3ImageClientError(RuntimeError):
    pass


def segment(
    image_path: str | Path,
    prompt: str,
    output_dir: str | Path,
    *,
    base_url: str = BASE_URL,
    token: str = TOKEN,
    confidence_threshold: float | None = None,
    timeout: float = 300.0,
    opener: Callable[[Request, float], Any] | None = None,
) -> dict[str, Any]:
    image_path = Path(image_path)
    output_dir = Path(output_dir)
    boundary = f"serverfactory-sam3-{uuid.uuid4().hex}"
    body = _multipart_body(
        boundary=boundary,
        fields={
            "model": MODEL,
            "prompt": prompt,
            **(
                {"confidence_threshold": str(confidence_threshold)}
                if confidence_threshold is not None
                else {}
            ),
        },
        file_field="file",
        file_path=image_path,
    )

    request = Request(
        f"{base_url.rstrip('/')}/v1/images/segments",
        data=body,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": f"multipart/form-data; boundary={boundary}",
        },
        method="POST",
    )

    try:
        with (opener or _default_open)(request, timeout) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise Sam3ImageClientError(f"HTTP {exc.code}: {detail}") from exc

    _write_masks(payload, output_dir)
    return payload


def _multipart_body(
    *,
    boundary: str,
    fields: dict[str, str],
    file_field: str,
    file_path: Path,
) -> bytes:
    chunks: list[bytes] = []
    for name, value in fields.items():
        chunks.extend(
            [
                f"--{boundary}\r\n".encode("utf-8"),
                f'Content-Disposition: form-data; name="{name}"\r\n\r\n'.encode("utf-8"),
                str(value).encode("utf-8"),
                b"\r\n",
            ]
        )

    content_type = mimetypes.guess_type(file_path.name)[0] or "application/octet-stream"
    chunks.extend(
        [
            f"--{boundary}\r\n".encode("utf-8"),
            (
                f'Content-Disposition: form-data; name="{file_field}"; '
                f'filename="{file_path.name}"\r\n'
            ).encode("utf-8"),
            f"Content-Type: {content_type}\r\n\r\n".encode("utf-8"),
            file_path.read_bytes(),
            b"\r\n",
            f"--{boundary}--\r\n".encode("utf-8"),
        ]
    )
    return b"".join(chunks)


def _write_masks(payload: dict[str, Any], output_dir: Path) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    for segment in payload.get("segments", []):
        index = int(segment["index"])
        data = base64.b64decode(segment["mask_png_base64"])
        (output_dir / f"mask_{index:02d}.png").write_bytes(data)


def _default_open(request: Request, timeout: float) -> Any:
    return urlopen(request, timeout=timeout)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Segment an image with ServerFactory SAM3.")
    parser.add_argument("--image", required=True, type=Path, help="Input image path.")
    parser.add_argument("--prompt", required=True, help="Text prompt to segment.")
    parser.add_argument("--output-dir", required=True, type=Path, help="Directory for returned mask PNGs.")
    parser.add_argument("--base-url", default=BASE_URL, help="ServerFactory base URL.")
    parser.add_argument("--token", default=TOKEN, help="Bearer token.")
    parser.add_argument(
        "--confidence-threshold",
        type=float,
        default=None,
        help="Optional SAM3 confidence threshold override.",
    )
    parser.add_argument("--timeout", type=float, default=300.0, help="Request timeout in seconds.")
    args = parser.parse_args(argv)

    payload = segment(
        args.image,
        args.prompt,
        args.output_dir,
        base_url=args.base_url,
        token=args.token,
        confidence_threshold=args.confidence_threshold,
        timeout=args.timeout,
    )
    print(f"count={payload.get('count', 0)}")
    for segment_payload in payload.get("segments", []):
        print(
            "segment "
            f"{segment_payload['index']}: "
            f"score={segment_payload['score']} "
            f"box={segment_payload['box']}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
