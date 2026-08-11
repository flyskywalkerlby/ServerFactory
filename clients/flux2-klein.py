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
FLUX.2 Klein image editing client for ServerFactory.

Copy this single file to a downstream project and call it directly:

    python flux2-klein.py --image input.png --prompt "keep subject, change background to rainy night" --output-dir outputs --base-url http://127.0.0.1:8866

The client uploads image bytes as multipart/form-data. It does not send local
filesystem paths to ServerFactory.
"""


BASE_URL = "http://127.0.0.1:8866"
TOKEN = "serverfactory-token"
MODEL = "flux2-klein"


class Flux2KleinClientError(RuntimeError):
    pass


def edit(
    image: str | Path,
    prompt: str,
    output_dir: str | Path,
    *,
    base_url: str = BASE_URL,
    token: str = TOKEN,
    negative_prompt: str | None = None,
    seed: int | None = None,
    steps: int | None = None,
    cfg: float | None = None,
    megapixels: float | None = None,
    batch_size: int | None = None,
    filename_prefix: str | None = None,
    return_files: bool = True,
    timeout: float | None = None,
    request_timeout: float = 7200.0,
    opener: Callable[[Request, float], Any] | None = None,
) -> dict[str, Any]:
    image = Path(image)
    output_dir = Path(output_dir)
    fields: dict[str, str] = {
        "model": MODEL,
        "prompt": prompt,
        "return_files": "true" if return_files else "false",
    }
    optional = {
        "negative_prompt": negative_prompt,
        "seed": seed,
        "steps": steps,
        "cfg": cfg,
        "megapixels": megapixels,
        "batch_size": batch_size,
        "filename_prefix": filename_prefix,
        "timeout": timeout,
    }
    for key, value in optional.items():
        if value is not None:
            fields[key] = str(value)

    body, content_type = _multipart_body(fields, image)
    request = Request(
        f"{base_url.rstrip('/')}/v1/images/edits",
        data=body,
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
        raise Flux2KleinClientError(f"HTTP {exc.code}: {detail}") from exc

    _write_outputs(payload, output_dir)
    return payload


def _multipart_body(fields: dict[str, str], image: Path) -> tuple[bytes, str]:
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

    content_type = mimetypes.guess_type(image.name)[0] or "application/octet-stream"
    lines.extend(
        [
            f"--{boundary}".encode("utf-8"),
            (
                f'Content-Disposition: form-data; name="image"; filename="{image.name}"'
            ).encode("utf-8"),
            f"Content-Type: {content_type}".encode("utf-8"),
            b"",
            image.read_bytes(),
            f"--{boundary}--".encode("utf-8"),
            b"",
        ]
    )
    return b"\r\n".join(lines), f"multipart/form-data; boundary={boundary}"


def _write_outputs(payload: dict[str, Any], output_dir: Path) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    for index, item in enumerate(payload.get("outputs", [])):
        encoded = item.get("content_base64")
        if not encoded:
            continue
        filename = Path(str(item.get("filename") or f"output_{index:02d}.png")).name
        (output_dir / filename).write_bytes(base64.b64decode(encoded))
    (output_dir / "run_manifest.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def _default_open(request: Request, timeout: float) -> Any:
    return urlopen(request, timeout=timeout)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Edit an image with ServerFactory FLUX.2 Klein."
    )
    parser.add_argument("--image", required=True, type=Path, help="Local input image to upload.")
    parser.add_argument("--prompt", required=True, help="Edit instruction sent to FLUX.2 Klein.")
    parser.add_argument(
        "--output-dir",
        required=True,
        type=Path,
        help="Directory for returned images and run_manifest.json.",
    )
    parser.add_argument("--base-url", default=BASE_URL, help="ServerFactory base URL.")
    parser.add_argument("--token", default=TOKEN, help="Bearer token.")
    parser.add_argument("--negative-prompt", default=None, help="Optional negative prompt.")
    parser.add_argument("--seed", type=int, default=None, help="Generation seed.")
    parser.add_argument("--steps", type=int, default=None, help="Sampling steps.")
    parser.add_argument("--cfg", type=float, default=None, help="CFG value.")
    parser.add_argument(
        "--megapixels",
        type=float,
        default=None,
        help="Input/output total-pixel target in megapixels.",
    )
    parser.add_argument("--batch-size", type=int, default=None, help="Output batch size.")
    parser.add_argument(
        "--filename-prefix",
        default=None,
        help="ComfyUI SaveImage filename prefix.",
    )
    parser.add_argument(
        "--no-return-files",
        action="store_true",
        help="Return only ComfyUI output metadata, without base64 image payloads.",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=None,
        help="FLUX.2 Klein timeout in seconds. Defaults to server config.",
    )
    parser.add_argument(
        "--request-timeout",
        type=float,
        default=7200.0,
        help="HTTP request timeout in seconds.",
    )
    args = parser.parse_args(argv)

    payload = edit(
        args.image,
        args.prompt,
        args.output_dir,
        base_url=args.base_url,
        token=args.token,
        negative_prompt=args.negative_prompt,
        seed=args.seed,
        steps=args.steps,
        cfg=args.cfg,
        megapixels=args.megapixels,
        batch_size=args.batch_size,
        filename_prefix=args.filename_prefix,
        return_files=not args.no_return_files,
        timeout=args.timeout,
        request_timeout=args.request_timeout,
    )
    print(f"prompt_id={payload.get('prompt_id')}")
    print(f"status={payload.get('status', {}).get('status_str', 'unknown')}")
    print(f"outputs={len(payload.get('outputs', []))}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
