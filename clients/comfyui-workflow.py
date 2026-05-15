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
ComfyUI workflow client for ServerFactory.

Copy this single file to a downstream project and call it directly:

    python comfyui-workflow.py --workflow workflow.json --output-dir outputs --base-url http://127.0.0.1:8866

If the response contains base64 file payloads, this client writes them into output-dir.
It always writes the full JSON response to output-dir/run_manifest.json.
"""


BASE_URL = "http://127.0.0.1:8866"
TOKEN = "serverfactory-token"
MODEL = "comfyui-workflow"


class ComfyUIWorkflowClientError(RuntimeError):
    pass


def run_workflow(
    workflow_path: str | Path,
    output_dir: str | Path,
    *,
    base_url: str = BASE_URL,
    token: str = TOKEN,
    workflow_base_dir: str | None = None,
    return_files: bool = True,
    timeout: float | None = None,
    request_timeout: float = 7200.0,
    opener: Callable[[Request, float], Any] | None = None,
) -> dict[str, Any]:
    workflow_path = Path(workflow_path)
    output_dir = Path(output_dir)
    boundary = f"serverfactory-comfyui-{uuid.uuid4().hex}"
    fields = {
        "model": MODEL,
        "return_files": "true" if return_files else "false",
    }
    if workflow_base_dir is not None:
        fields["workflow_base_dir"] = workflow_base_dir
    if timeout is not None:
        fields["timeout"] = str(timeout)

    body = _multipart_body(
        boundary=boundary,
        fields=fields,
        file_field="workflow",
        file_path=workflow_path,
    )
    request = Request(
        f"{base_url.rstrip('/')}/v1/comfyui/workflows",
        data=body,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": f"multipart/form-data; boundary={boundary}",
        },
        method="POST",
    )

    try:
        with (opener or _default_open)(request, request_timeout) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise ComfyUIWorkflowClientError(f"HTTP {exc.code}: {detail}") from exc

    _write_outputs(payload, output_dir)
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

    content_type = mimetypes.guess_type(file_path.name)[0] or "application/json"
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


def _write_outputs(payload: dict[str, Any], output_dir: Path) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    for index, item in enumerate(payload.get("outputs", [])):
        encoded = item.get("content_base64")
        if not encoded:
            continue
        filename = Path(str(item.get("filename") or f"output_{index:02d}.bin")).name
        (output_dir / filename).write_bytes(base64.b64decode(encoded))
    (output_dir / "run_manifest.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def _default_open(request: Request, timeout: float) -> Any:
    return urlopen(request, timeout=timeout)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run a ComfyUI workflow through ServerFactory.")
    parser.add_argument("--workflow", required=True, type=Path, help="ComfyUI API workflow JSON.")
    parser.add_argument(
        "--output-dir",
        required=True,
        type=Path,
        help="Directory for returned files and run_manifest.json.",
    )
    parser.add_argument("--base-url", default=BASE_URL, help="ServerFactory base URL.")
    parser.add_argument("--token", default=TOKEN, help="Bearer token.")
    parser.add_argument(
        "--workflow-base-dir",
        default=None,
        help="Server-side base directory for relative LoadImage or LoadAudio workflow inputs.",
    )
    parser.add_argument(
        "--no-return-files",
        action="store_true",
        help="Return only ComfyUI output metadata, without base64 file payloads.",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=None,
        help="ComfyUI workflow timeout in seconds. Defaults to server config.",
    )
    parser.add_argument(
        "--request-timeout",
        type=float,
        default=7200.0,
        help="HTTP request timeout in seconds.",
    )
    args = parser.parse_args(argv)

    payload = run_workflow(
        args.workflow,
        args.output_dir,
        base_url=args.base_url,
        token=args.token,
        workflow_base_dir=args.workflow_base_dir,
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
