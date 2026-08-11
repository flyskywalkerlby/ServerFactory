from __future__ import annotations

import base64
import json
import os
import subprocess
import threading
import time
import uuid
from pathlib import Path
from typing import Any, Callable

from serverfactory.config import BlenderPythonConfig
from serverfactory.providers.base import ModelMetadata, ProviderBase


ProcessRunner = Callable[..., subprocess.CompletedProcess[bytes]]


class BlenderPythonProvider(ProviderBase):
    def __init__(
        self,
        config: BlenderPythonConfig,
        *,
        model_id: str = "blender-python",
        process_runner: ProcessRunner | None = None,
        run_id_factory: Callable[[], str] | None = None,
    ) -> None:
        self._config = config
        self._model_id = model_id
        self._process_runner = process_runner or subprocess.run
        self._run_id_factory = run_id_factory or _run_id
        self._lock = threading.Lock()

    @property
    def metadata(self) -> ModelMetadata:
        return ModelMetadata(
            id=self._model_id,
            modality="blender",
            backend="blender-subprocess",
            loaded=False,
            description="Generic Blender Python script execution through background Blender",
            defaults={
                "blender_exe": str(self._config.blender_exe),
                "runs_root": str(self._config.runs_root),
                "timeout": self._config.timeout,
                "max_return_file_bytes": self._config.max_return_file_bytes,
                "upload": "multipart/form-data script file plus optional assets files",
            },
        )

    def health(self) -> dict[str, object]:
        return {
            "ok": self._config.blender_exe.exists(),
            "blender_exe": str(self._config.blender_exe),
            "blender_exe_exists": self._config.blender_exe.exists(),
            "runs_root": str(self._config.runs_root),
            "runs_root_exists": self._config.runs_root.exists(),
            "loaded": False,
        }

    def load(self) -> dict[str, object]:
        health = self.health()
        if not health["blender_exe_exists"]:
            raise RuntimeError(f"Blender executable not found: {self._config.blender_exe}")
        return {
            "ok": True,
            "backend": "blender-subprocess",
            "action": "check_runtime",
            "loaded_before": False,
            "loaded_after": False,
            "load_scope": "runtime_check",
            "blender_exe": str(self._config.blender_exe),
            "note": "Blender is started per request and exits when the script finishes.",
        }

    def unload(self) -> dict[str, object]:
        return {
            "ok": True,
            "backend": "blender-subprocess",
            "action": "noop",
            "loaded_before": False,
            "loaded_after": False,
            "note": "Blender runs as a per-request subprocess; there is no persistent model to unload.",
        }

    def run_script(
        self,
        *,
        script_bytes: bytes,
        script_filename: str | None = None,
        assets: list[dict[str, bytes | str]] | None = None,
        params_json: str | None = None,
        return_files: bool = True,
        timeout: float | None = None,
    ) -> dict[str, object]:
        params_text = params_json if params_json is not None else "{}"
        params = _parse_params(params_text)
        run_id = self._run_id_factory()
        run_dir = self._config.runs_root / run_id
        script_dir = run_dir / "script"
        input_dir = run_dir / "inputs"
        output_dir = run_dir / "outputs"
        logs_dir = run_dir / "logs"
        for directory in (script_dir, input_dir, output_dir, logs_dir):
            directory.mkdir(parents=True, exist_ok=True)

        script_path = script_dir / _safe_filename(script_filename or "script.py")
        script_path.write_bytes(script_bytes)
        for asset in assets or []:
            filename = _safe_filename(str(asset.get("filename") or "asset.bin"))
            content = asset.get("content")
            if not isinstance(content, bytes):
                raise ValueError("asset content must be bytes")
            (input_dir / filename).write_bytes(content)

        params_path = input_dir / "params.json"
        params_path.write_text(json.dumps(params, ensure_ascii=False, indent=2), encoding="utf-8")
        env = {
            **os.environ,
            "SERVERFACTORY_RUN_DIR": _path_for_blender(run_dir, self._config),
            "SERVERFACTORY_INPUT_DIR": _path_for_blender(input_dir, self._config),
            "SERVERFACTORY_OUTPUT_DIR": _path_for_blender(output_dir, self._config),
            "SERVERFACTORY_PARAMS_JSON": params_text,
        }
        if str(self._config.blender_exe).startswith("/mnt/"):
            env["WSLENV"] = _append_wslenv(
                env.get("WSLENV"),
                [
                    "SERVERFACTORY_RUN_DIR",
                    "SERVERFACTORY_INPUT_DIR",
                    "SERVERFACTORY_OUTPUT_DIR",
                    "SERVERFACTORY_PARAMS_JSON",
                ],
            )
        command = [
            str(self._config.blender_exe),
            "--background",
            "--python",
            _path_for_blender(script_path, self._config),
            "--",
            "--input-dir",
            _path_for_blender(input_dir, self._config),
            "--output-dir",
            _path_for_blender(output_dir, self._config),
            "--params-file",
            _path_for_blender(params_path, self._config),
        ]
        start = time.time()
        with self._lock:
            try:
                completed = self._process_runner(
                    command,
                    capture_output=True,
                    timeout=self._config.timeout if timeout is None else timeout,
                    env=env,
                    cwd=str(run_dir),
                )
            except subprocess.TimeoutExpired as exc:
                duration = time.time() - start
                stdout = _decode(exc.stdout)
                stderr = _decode(exc.stderr)
                _write_logs(logs_dir, stdout, stderr)
                result = {
                    "run_id": run_id,
                    "status": "timeout",
                    "exit_code": None,
                    "duration_seconds": duration,
                    "run_dir": str(run_dir),
                    "parameters": params,
                    "outputs": _collect_outputs(output_dir, return_files, self._config),
                    "stdout_tail": _tail(stdout),
                    "stderr_tail": _tail(stderr),
                }
                _write_manifest(run_dir, result)
                raise TimeoutError(f"timeout running Blender script run_id={run_id}") from exc

        duration = time.time() - start
        stdout = _decode(completed.stdout)
        stderr = _decode(completed.stderr)
        _write_logs(logs_dir, stdout, stderr)
        result = {
            "run_id": run_id,
            "status": _status_from_process(completed.returncode, stderr),
            "exit_code": completed.returncode,
            "duration_seconds": duration,
            "run_dir": str(run_dir),
            "parameters": params,
            "outputs": _collect_outputs(output_dir, return_files, self._config),
            "stdout_tail": _tail(stdout),
            "stderr_tail": _tail(stderr),
        }
        _write_manifest(run_dir, result)
        return result


def _parse_params(params_json: str) -> dict[str, Any]:
    try:
        params = json.loads(params_json)
    except json.JSONDecodeError as exc:
        raise ValueError(f"params must be valid JSON: {exc}") from exc
    if not isinstance(params, dict):
        raise ValueError("params must be a JSON object")
    return params


def _path_for_blender(path: Path, config: BlenderPythonConfig) -> str:
    if not str(config.blender_exe).startswith("/mnt/"):
        return str(path)
    try:
        completed = subprocess.run(
            ["wslpath", "-w", str(path)],
            capture_output=True,
            text=True,
            check=True,
        )
    except Exception:
        return str(path)
    return completed.stdout.strip() or str(path)


def _append_wslenv(current: str | None, names: list[str]) -> str:
    existing = [item for item in (current or "").split(":") if item]
    for name in names:
        if name not in existing:
            existing.append(name)
    return ":".join(existing)


def _safe_filename(filename: str) -> str:
    name = Path(filename.replace("\\", "/")).name
    return name or "file.bin"


def _collect_outputs(
    output_dir: Path, return_files: bool, config: BlenderPythonConfig
) -> list[dict[str, object]]:
    outputs: list[dict[str, object]] = []
    for path in sorted(item for item in output_dir.rglob("*") if item.is_file()):
        relative_path = path.relative_to(output_dir).as_posix()
        row: dict[str, object] = {
            "filename": path.name,
            "relative_path": relative_path,
            "size_bytes": path.stat().st_size,
            "server_path": str(path),
        }
        if return_files:
            if path.stat().st_size <= config.max_return_file_bytes:
                row["content_base64"] = base64.b64encode(path.read_bytes()).decode("ascii")
            else:
                row["content_base64_omitted"] = True
                row["content_base64_omitted_reason"] = "file exceeds max_return_file_bytes"
        outputs.append(row)
    return outputs


def _write_logs(logs_dir: Path, stdout: str, stderr: str) -> None:
    (logs_dir / "stdout.txt").write_text(stdout, encoding="utf-8")
    (logs_dir / "stderr.txt").write_text(stderr, encoding="utf-8")


def _write_manifest(run_dir: Path, result: dict[str, object]) -> None:
    (run_dir / "manifest.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def _decode(raw: object) -> str:
    if raw is None:
        return ""
    if isinstance(raw, bytes):
        return raw.decode("utf-8", errors="replace")
    return str(raw)


def _status_from_process(returncode: int, stderr: str) -> str:
    if returncode != 0:
        return "failed"
    failure_markers = (
        "Traceback (most recent call last)",
        "Error: Python",
        "OSError: Python file",
    )
    if any(marker in stderr for marker in failure_markers):
        return "failed"
    return "success"


def _tail(value: str, limit: int = 4000) -> str:
    return value[-limit:]


def _run_id() -> str:
    stamp = time.strftime("%Y%m%d_%H%M%S")
    return f"{stamp}_{uuid.uuid4().hex[:8]}"
