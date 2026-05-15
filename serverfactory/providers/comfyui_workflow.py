from __future__ import annotations

import base64
import json
import os
import shutil
import subprocess
import tempfile
import time
import uuid
from pathlib import Path
from typing import Any, Callable
from urllib import parse, request

from serverfactory.config import ComfyUIWorkflowConfig
from serverfactory.providers.base import ModelMetadata, ProviderBase


class ComfyUIWorkflowProvider(ProviderBase):
    def __init__(
        self,
        config: ComfyUIWorkflowConfig,
        *,
        model_id: str = "comfyui-workflow",
        client_factory: Callable[[ComfyUIWorkflowConfig], Any] | None = None,
    ) -> None:
        self._config = config
        self._model_id = model_id
        self._client_factory = client_factory
        self._client: Any | None = None

    @property
    def metadata(self) -> ModelMetadata:
        return ModelMetadata(
            id=self._model_id,
            modality="workflow",
            backend="comfyui",
            loaded=self._client is not None,
            description="ComfyUI API workflow runner",
            defaults={
                "server": self._config.server,
                "windows_bridge": self._config.windows_bridge,
                "timeout": self._config.timeout,
                "poll_interval": self._config.poll_interval,
            },
        )

    def health(self) -> dict[str, object]:
        request_script = self._config.scripts_root / "windows_comfyui_request.ps1"
        fetch_script = self._config.scripts_root / "windows_comfyui_fetch_file.ps1"
        return {
            "ok": (not self._config.windows_bridge)
            or (request_script.exists() and fetch_script.exists()),
            "server": self._config.server,
            "windows_bridge": self._config.windows_bridge,
            "scripts_root": str(self._config.scripts_root),
            "scripts_root_exists": self._config.scripts_root.exists(),
            "request_script_exists": request_script.exists(),
            "fetch_script_exists": fetch_script.exists(),
            "input_root": str(self._config.input_root),
            "input_root_exists": self._config.input_root.exists(),
            "loaded": self._client is not None,
        }

    def load(self) -> dict[str, object]:
        loaded_before = self._client is not None
        readiness = self._ensure_backend_ready(loaded_before=loaded_before)
        return _comfyui_load_payload(
            backend="comfyui",
            loaded_before=loaded_before,
            loaded_after=self._client is not None,
            readiness=readiness,
            note=(
                "ComfyUI backend is ready; model weights are loaded by ComfyUI "
                "when a workflow runs."
            ),
        )

    def unload(self) -> dict[str, object]:
        loaded_before = self._client is not None
        payload = self._load_client().free_memory()
        self._client = None
        return {
            **payload,
            "loaded_before": loaded_before,
            "loaded_after": self._client is not None,
        }

    def run_workflow(
        self,
        workflow_bytes: bytes,
        *,
        workflow_filename: str | None = None,
        workflow_base_dir: str | None = None,
        return_files: bool = True,
        timeout: float | None = None,
    ) -> dict[str, object]:
        workflow = _load_prompt(workflow_bytes, workflow_filename=workflow_filename)
        base_dir = Path(workflow_base_dir) if workflow_base_dir else None
        staged_inputs = _stage_external_inputs(workflow, base_dir, self._config.input_root)
        client = self._ready_client()

        prompt_id = client.queue_prompt(workflow)
        history_item = client.wait(
            prompt_id,
            timeout=self._config.timeout if timeout is None else timeout,
            poll_interval=self._config.poll_interval,
        )

        outputs = []
        for item in _iter_history_files(history_item):
            row = {
                "node_id": item["node_id"],
                "kind": item["output_kind"],
                "filename": item["filename"],
                "subfolder": item.get("subfolder") or "",
                "type": item.get("type") or "output",
            }
            if return_files:
                data = client.fetch(item)
                row["size_bytes"] = len(data)
                row["content_base64"] = base64.b64encode(data).decode("ascii")
            outputs.append(row)

        return {
            "prompt_id": prompt_id,
            "status": history_item.get("status", {}),
            "staged_inputs": staged_inputs,
            "outputs": outputs,
        }

    def _load_client(self) -> Any:
        if self._client is None:
            if self._client_factory is not None:
                self._client = self._client_factory(self._config)
            else:
                self._client = ComfyUIClient(self._config)
        return self._client

    def _ready_client(self) -> Any:
        client = self._load_client()
        client.ensure_ready()
        return client

    def _ensure_backend_ready(self, *, loaded_before: bool) -> dict[str, object]:
        try:
            return self._load_client().ensure_ready()
        except Exception:
            if not loaded_before:
                self._client = None
            raise


class ComfyUIClient:
    def __init__(self, config: ComfyUIWorkflowConfig) -> None:
        self._config = config
        self.server = config.server.rstrip("/")
        self.client_id = str(uuid.uuid4())

    def check_ready(self) -> dict[str, Any]:
        payload = self._http_json("GET", "/system_stats")
        if not payload:
            raise RuntimeError(f"empty ComfyUI readiness response from {self.server}")
        return payload

    def ensure_ready(
        self,
        *,
        startup_timeout: float = 180.0,
        poll_interval: float = 1.0,
    ) -> dict[str, object]:
        try:
            self.check_ready()
            return {
                "ok": True,
                "backend": "comfyui",
                "action": "connect",
                "backend_started": False,
                "server": self.server,
            }
        except Exception as first_exc:
            if not self._config.windows_bridge:
                raise RuntimeError(
                    f"ComfyUI backend is not reachable at {self.server}."
                ) from first_exc

        start_pid = self._start_windows_backend()
        deadline = time.time() + startup_timeout
        last_exc: Exception | None = None
        while time.time() <= deadline:
            try:
                self.check_ready()
                result = {
                    "ok": True,
                    "backend": "comfyui",
                    "action": "start_backend",
                    "backend_started": True,
                    "server": self.server,
                }
                if start_pid:
                    result["start_pid"] = start_pid
                return result
            except Exception as exc:
                last_exc = exc
                if poll_interval > 0:
                    time.sleep(poll_interval)

        raise TimeoutError(
            f"timeout waiting for ComfyUI backend at {self.server}"
        ) from last_exc

    def _start_windows_backend(self) -> str | None:
        script = self._config.scripts_root / "start_windows_comfyui.ps1"
        if not script.exists():
            raise RuntimeError(f"ComfyUI start script not found: {script}")
        command = [
            "powershell.exe",
            "-ExecutionPolicy",
            "Bypass",
            "-File",
            str(script),
        ]
        completed = subprocess.run(
            command,
            capture_output=True,
            timeout=60,
            env=self._windows_env(),
        )
        if completed.returncode != 0:
            stderr = _decode_process_output(completed.stderr)
            raise RuntimeError(stderr or "failed to start ComfyUI backend")
        return _decode_process_output(completed.stdout) or None

    def queue_prompt(self, prompt: dict[str, Any]) -> str:
        body = {"prompt": prompt, "client_id": self.client_id}
        return self._http_json("POST", "/prompt", body)["prompt_id"]

    def wait(self, prompt_id: str, *, timeout: float, poll_interval: float) -> dict[str, Any]:
        started = time.time()
        while True:
            history = self._http_json("GET", f"/history/{prompt_id}")
            if prompt_id in history:
                return history[prompt_id]
            if time.time() - started > timeout:
                raise TimeoutError(f"timeout waiting for prompt_id={prompt_id}")
            time.sleep(poll_interval)

    def fetch(self, item: dict[str, Any]) -> bytes:
        filename = item["filename"]
        subfolder = item.get("subfolder") or ""
        folder_type = item.get("type") or "output"
        if self._config.windows_bridge:
            return self._windows_fetch(filename, subfolder, folder_type)

        query = parse.urlencode(
            {"filename": filename, "subfolder": subfolder, "type": folder_type}
        )
        with request.urlopen(f"{self.server}/view?{query}", timeout=600) as response:
            return response.read()

    def free_memory(self) -> dict[str, object]:
        self._http_json("POST", "/free", {"unload_models": True, "free_memory": True})
        return {
            "ok": True,
            "backend": "comfyui",
            "action": "free_memory",
        }

    def _http_json(
        self, method: str, path: str, body: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        if self._config.windows_bridge:
            raw = self._windows_request(method, path, body)
            if not raw.strip():
                return {}
            return json.loads(raw)

        url = self.server + path
        if method == "GET":
            with request.urlopen(url, timeout=120) as response:
                raw = response.read().decode("utf-8")
                if not raw.strip():
                    return {}
                return json.loads(raw)
        data = json.dumps(body or {}, ensure_ascii=False).encode("utf-8")
        req = request.Request(
            url,
            data=data,
            method="POST",
            headers={"Content-Type": "application/json; charset=utf-8"},
        )
        with request.urlopen(req, timeout=600) as response:
            raw = response.read().decode("utf-8")
            if not raw.strip():
                return {}
            return json.loads(raw)

    def _windows_request(
        self, method: str, path: str, body: dict[str, Any] | None = None
    ) -> str:
        script = self._config.scripts_root / "windows_comfyui_request.ps1"
        if body is None:
            command = [
                "powershell.exe",
                "-ExecutionPolicy",
                "Bypass",
                "-File",
                str(script),
                method,
                path,
            ]
            completed = subprocess.run(
                command,
                capture_output=True,
                timeout=180,
                env=self._windows_env(),
            )
            stdout = _decode_process_output(completed.stdout)
            stderr = _decode_process_output(completed.stderr)
            if completed.returncode != 0 or stderr:
                raise RuntimeError(stderr or stdout)
            return stdout

        with tempfile.NamedTemporaryFile("w", encoding="utf-8", suffix=".json", delete=False) as file:
            json.dump(body, file, ensure_ascii=False)
            payload_path = Path(file.name)
        try:
            command = [
                "powershell.exe",
                "-ExecutionPolicy",
                "Bypass",
                "-File",
                str(script),
                method,
                path,
                "",
                _wsl_to_windows(payload_path),
            ]
            completed = subprocess.run(
                command,
                capture_output=True,
                timeout=600,
                env=self._windows_env(),
            )
            stdout = _decode_process_output(completed.stdout)
            stderr = _decode_process_output(completed.stderr)
            if completed.returncode != 0 or stderr:
                raise RuntimeError(stderr or stdout)
            return stdout
        finally:
            payload_path.unlink(missing_ok=True)

    def _windows_fetch(self, filename: str, subfolder: str, folder_type: str) -> bytes:
        fd, tmp_name = tempfile.mkstemp(prefix="serverfactory-comfyui-", suffix=".bin")
        os.close(fd)
        tmp_path = Path(tmp_name)
        tmp_path.unlink(missing_ok=True)
        script = self._config.scripts_root / "windows_comfyui_fetch_file.ps1"
        command = [
            "powershell.exe",
            "-ExecutionPolicy",
            "Bypass",
            "-File",
            str(script),
            filename,
            subfolder,
            folder_type,
            _wsl_to_windows(tmp_path),
        ]
        try:
            subprocess.run(
                command,
                check=True,
                capture_output=True,
                timeout=600,
                env=self._windows_env(),
            )
            return tmp_path.read_bytes()
        finally:
            tmp_path.unlink(missing_ok=True)

    def _windows_env(self) -> dict[str, str]:
        env = os.environ.copy()
        port = parse.urlparse(self.server).port
        if port is not None:
            env["COMFYUI_PORT"] = str(port)
        return env


def _comfyui_load_payload(
    *,
    backend: str,
    loaded_before: bool,
    loaded_after: bool,
    readiness: dict[str, object],
    note: str,
    extra: dict[str, object] | None = None,
) -> dict[str, object]:
    payload: dict[str, object] = {
        "ok": True,
        "backend": backend,
        "action": readiness.get("action", "connect"),
        "loaded_before": loaded_before,
        "loaded_after": loaded_after,
        "load_scope": "comfyui_backend",
        "backend_started": bool(readiness.get("backend_started", False)),
        "server": readiness.get("server", ""),
        "note": note,
    }
    if readiness.get("start_pid"):
        payload["start_pid"] = readiness["start_pid"]
    if extra:
        payload.update(extra)
    return payload


def _decode_process_output(raw: object) -> str:
    if isinstance(raw, bytes):
        return raw.decode("utf-8", errors="replace").strip()
    return str(raw or "").strip()


def _load_prompt(workflow_bytes: bytes, *, workflow_filename: str | None = None) -> dict[str, Any]:
    try:
        data = json.loads(workflow_bytes.decode("utf-8"))
    except json.JSONDecodeError as exc:
        name = workflow_filename or "workflow"
        raise ValueError(f"Invalid ComfyUI workflow JSON: {name}") from exc
    if isinstance(data, dict) and isinstance(data.get("prompt"), dict):
        return data["prompt"]
    if not isinstance(data, dict):
        raise TypeError("ComfyUI workflow must be a JSON object.")
    return data


def _stage_external_inputs(
    prompt: dict[str, Any], base_dir: Path | None, input_root: Path
) -> list[dict[str, str]]:
    staged = []
    for node_id, node in prompt.items():
        if not isinstance(node, dict):
            continue
        class_type = node.get("class_type")
        field = "image" if class_type == "LoadImage" else "audio" if class_type == "LoadAudio" else None
        if field is None:
            continue
        inputs = node.get("inputs", {})
        if not isinstance(inputs, dict):
            continue
        raw = inputs.get(field)
        if not isinstance(raw, str) or not _is_external_path(raw):
            continue
        source = _resolve_input_path(raw, base_dir)
        if source is None:
            raise FileNotFoundError(f"cannot resolve {field} input for node {node_id}: {raw}")
        staged_name = _stage_file(source, input_root)
        inputs[field] = staged_name
        inputs["upload"] = field
        staged.append(
            {
                "node_id": str(node_id),
                "field": field,
                "source": str(source),
                "staged": staged_name,
            }
        )
    return staged


def _is_external_path(raw: str) -> bool:
    return "/" in raw or "\\" in raw or (len(raw) >= 3 and raw[1:3] in (":\\", ":/"))


def _resolve_input_path(raw: str, base_dir: Path | None) -> Path | None:
    candidates: list[Path] = []
    if len(raw) >= 3 and raw[1:3] in (":\\", ":/"):
        converted = subprocess.run(["wslpath", "-u", raw], capture_output=True, text=True)
        if converted.returncode == 0:
            candidates.append(Path(converted.stdout.strip()))
    path = Path(raw)
    candidates.append(path if path.is_absolute() else (base_dir / path if base_dir else path))
    for candidate in candidates:
        if candidate.exists() and candidate.is_file():
            return candidate.resolve()
    return None


def _stage_file(source: Path, input_root: Path) -> str:
    input_root.mkdir(parents=True, exist_ok=True)
    destination = input_root / source.name
    if destination.exists() and destination.resolve() != source.resolve():
        stem = source.stem
        suffix = source.suffix
        index = 1
        while destination.exists():
            destination = input_root / f"{stem}_{index:03d}{suffix}"
            index += 1
    if not destination.exists():
        shutil.copy2(source, destination)
    return destination.name


def _iter_history_files(history_item: dict[str, Any]) -> list[dict[str, Any]]:
    rows = []
    outputs = history_item.get("outputs") or {}
    for node_id, output in outputs.items():
        if not isinstance(output, dict):
            continue
        for key in ("images", "gifs", "videos", "audio"):
            values = output.get(key) or []
            if isinstance(values, dict):
                values = [values]
            for item in values:
                if isinstance(item, dict) and item.get("filename"):
                    row = dict(item)
                    row["node_id"] = str(node_id)
                    row["output_kind"] = key
                    rows.append(row)
    return rows


def _wsl_to_windows(path: Path) -> str:
    completed = subprocess.run(
        ["wslpath", "-w", str(path)],
        capture_output=True,
        check=True,
        text=True,
    )
    return completed.stdout.strip()
