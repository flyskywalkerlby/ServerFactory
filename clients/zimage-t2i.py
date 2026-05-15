from __future__ import annotations

import argparse
import base64
import json
from collections.abc import Sequence
from pathlib import Path
from typing import Any, Callable
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen


"""
ZImage text-to-image client for ServerFactory.

Copy this single file to a downstream project and call it directly:

    python zimage-t2i.py --prompt "quiet mountain shrine at dusk" --output-dir outputs --base-url http://127.0.0.1:8866

The client writes generated images into output-dir and saves the full response as run_manifest.json.
"""


BASE_URL = "http://127.0.0.1:8866"
TOKEN = "serverfactory-token"
MODEL = "zimage-t2i"


class ZImageT2IClientError(RuntimeError):
    pass


def generate(
    prompt: str,
    output_dir: str | Path,
    *,
    base_url: str = BASE_URL,
    token: str = TOKEN,
    negative_prompt: str | None = None,
    width: int | None = None,
    height: int | None = None,
    seed: int | None = None,
    steps: int | None = None,
    cfg: float | None = None,
    denoise: float | None = None,
    batch_size: int | None = None,
    filename_prefix: str | None = None,
    return_files: bool = True,
    timeout: float | None = None,
    request_timeout: float = 7200.0,
    opener: Callable[[Request, float], Any] | None = None,
) -> dict[str, Any]:
    output_dir = Path(output_dir)
    fields: dict[str, str] = {
        "model": MODEL,
        "prompt": prompt,
        "return_files": "true" if return_files else "false",
    }
    optional = {
        "negative_prompt": negative_prompt,
        "width": width,
        "height": height,
        "seed": seed,
        "steps": steps,
        "cfg": cfg,
        "denoise": denoise,
        "batch_size": batch_size,
        "filename_prefix": filename_prefix,
        "timeout": timeout,
    }
    for key, value in optional.items():
        if value is not None:
            fields[key] = str(value)

    data = urlencode(fields).encode("utf-8")
    request = Request(
        f"{base_url.rstrip('/')}/v1/images/generations",
        data=data,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/x-www-form-urlencoded",
        },
        method="POST",
    )

    try:
        with (opener or _default_open)(request, request_timeout) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise ZImageT2IClientError(f"HTTP {exc.code}: {detail}") from exc

    _write_outputs(payload, output_dir)
    return payload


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
    parser = argparse.ArgumentParser(description="Generate an image with ServerFactory ZImage.")
    parser.add_argument("--prompt", required=True, help="Final prompt text sent to ZImage.")
    parser.add_argument(
        "--output-dir",
        required=True,
        type=Path,
        help="Directory for returned images and run_manifest.json.",
    )
    parser.add_argument("--base-url", default=BASE_URL, help="ServerFactory base URL.")
    parser.add_argument("--token", default=TOKEN, help="Bearer token.")
    parser.add_argument("--negative-prompt", default=None, help="Optional negative prompt.")
    parser.add_argument("--width", type=int, default=None, help="Output width.")
    parser.add_argument("--height", type=int, default=None, help="Output height.")
    parser.add_argument("--seed", type=int, default=None, help="Generation seed.")
    parser.add_argument("--steps", type=int, default=None, help="Sampling steps.")
    parser.add_argument("--cfg", type=float, default=None, help="CFG value.")
    parser.add_argument("--denoise", type=float, default=None, help="Denoise value.")
    parser.add_argument("--batch-size", type=int, default=None, help="Batch size.")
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
        help="ZImage generation timeout in seconds. Defaults to server config.",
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
        width=args.width,
        height=args.height,
        seed=args.seed,
        steps=args.steps,
        cfg=args.cfg,
        denoise=args.denoise,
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
