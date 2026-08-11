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
Generic Blender Python client for ServerFactory.

Copy this single file to a downstream project and call it directly:

    python blender-python.py --script scene.py --asset texture.png --output-dir outputs --base-url http://127.0.0.1:8866

The client uploads script and asset bytes as multipart/form-data. It does not
send local filesystem paths to ServerFactory.
"""


BASE_URL = "http://127.0.0.1:8866"
TOKEN = "serverfactory-token"
MODEL = "blender-python"


class BlenderPythonClientError(RuntimeError):
    pass


def run_blender_script(
    script: str | Path,
    output_dir: str | Path,
    *,
    base_url: str = BASE_URL,
    token: str = TOKEN,
    assets: Sequence[str | Path] | None = None,
    params: str | None = None,
    return_files: bool = True,
    timeout: float | None = None,
    request_timeout: float = 7200.0,
    opener: Callable[[Request, float], Any] | None = None,
) -> dict[str, Any]:
    script = Path(script)
    output_dir = Path(output_dir)
    fields: dict[str, str] = {
        "model": MODEL,
        "return_files": "true" if return_files else "false",
    }
    optional = {"params": params, "timeout": timeout}
    for key, value in optional.items():
        if value is not None:
            fields[key] = str(value)

    body, content_type = _multipart_body(fields, script, [Path(item) for item in assets or []])
    request = Request(
        f"{base_url.rstrip('/')}/v1/blender/scripts",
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
        raise BlenderPythonClientError(f"HTTP {exc.code}: {detail}") from exc

    _write_outputs(payload, output_dir)
    return payload


def _multipart_body(
    fields: dict[str, str],
    script: Path,
    assets: Sequence[Path],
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

    _append_file(lines, boundary, "script", script)
    for asset in assets:
        _append_file(lines, boundary, "assets", asset)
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


def _write_outputs(payload: dict[str, Any], output_dir: Path) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    for index, item in enumerate(payload.get("outputs", [])):
        encoded = item.get("content_base64")
        if not encoded:
            continue
        relative_path = Path(str(item.get("relative_path") or item.get("filename") or f"output_{index:02d}.bin"))
        target = output_dir / relative_path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(base64.b64decode(encoded))
    (output_dir / "run_manifest.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def _default_open(request: Request, timeout: float) -> Any:
    return urlopen(request, timeout=timeout)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Run a Blender Python script through ServerFactory."
    )
    parser.add_argument("--script", required=True, type=Path, help="Local Blender Python script to upload.")
    parser.add_argument(
        "--asset",
        action="append",
        type=Path,
        default=[],
        help="Optional local asset file to upload. Repeat for multiple files.",
    )
    parser.add_argument(
        "--params",
        default=None,
        help='Optional JSON object string passed to the script, for example {"camera":"front"}.',
    )
    parser.add_argument(
        "--output-dir",
        required=True,
        type=Path,
        help="Directory for returned files and run_manifest.json.",
    )
    parser.add_argument("--base-url", default=BASE_URL, help="ServerFactory base URL.")
    parser.add_argument("--token", default=TOKEN, help="Bearer token.")
    parser.add_argument(
        "--no-return-files",
        action="store_true",
        help="Return only output metadata, without base64 file payloads.",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=None,
        help="Blender subprocess timeout in seconds. Defaults to server config.",
    )
    parser.add_argument(
        "--request-timeout",
        type=float,
        default=7200.0,
        help="HTTP request timeout in seconds.",
    )
    args = parser.parse_args(argv)

    payload = run_blender_script(
        args.script,
        args.output_dir,
        base_url=args.base_url,
        token=args.token,
        assets=args.asset,
        params=args.params,
        return_files=not args.no_return_files,
        timeout=args.timeout,
        request_timeout=args.request_timeout,
    )
    print(f"run_id={payload.get('run_id')}")
    print(f"status={payload.get('status', 'unknown')}")
    print(f"outputs={len(payload.get('outputs', []))}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
