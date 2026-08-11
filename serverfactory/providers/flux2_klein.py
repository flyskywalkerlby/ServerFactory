from __future__ import annotations

import base64
import copy
import json
import random
import uuid
from dataclasses import replace
from pathlib import Path
from typing import Any, Callable

from serverfactory.config import ComfyUIWorkflowConfig, Flux2KleinConfig
from serverfactory.providers.base import ModelMetadata, ProviderBase
from serverfactory.providers.comfyui_workflow import (
    ComfyUIClient,
    _comfyui_load_payload,
    _iter_history_files,
)


class Flux2KleinProvider(ProviderBase):
    def __init__(
        self,
        config: Flux2KleinConfig,
        *,
        model_id: str = "flux2-klein",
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
            modality="image-edit",
            backend="comfyui-flux2-klein",
            loaded=self._client is not None,
            description="FLUX.2 Klein 4B image editing through fixed ComfyUI",
            defaults={
                "steps": self._config.steps,
                "cfg": self._config.cfg,
                "megapixels": self._config.megapixels,
                "batch_size": self._config.batch_size,
                "server": self._config.server,
                "upload": "multipart/form-data image file",
            },
        )

    def health(self) -> dict[str, object]:
        request_script = self._config.scripts_root / "windows_comfyui_request.ps1"
        fetch_script = self._config.scripts_root / "windows_comfyui_fetch_file.ps1"
        scripts_ok = (
            not self._config.windows_bridge
            or (request_script.exists() and fetch_script.exists())
        )
        return {
            "ok": self._config.base_workflow.exists() and scripts_ok,
            "base_workflow": str(self._config.base_workflow),
            "base_workflow_exists": self._config.base_workflow.exists(),
            "server": self._config.server,
            "windows_bridge": self._config.windows_bridge,
            "scripts_root": str(self._config.scripts_root),
            "scripts_root_exists": self._config.scripts_root.exists(),
            "request_script_exists": request_script.exists(),
            "fetch_script_exists": fetch_script.exists(),
            "input_root": str(self._config.input_root),
            "input_root_exists": self._config.input_root.exists(),
            "input_subdir": self._config.input_subdir,
            "loaded": self._client is not None,
        }

    def load(self) -> dict[str, object]:
        loaded_before = self._client is not None
        _load_workflow(self._config.base_workflow)
        readiness = self._ensure_backend_ready(loaded_before=loaded_before)
        return _comfyui_load_payload(
            backend="comfyui-flux2-klein",
            loaded_before=loaded_before,
            loaded_after=self._client is not None,
            readiness=readiness,
            note=(
                "ComfyUI backend is ready; Flux2 Klein weights load when an "
                "image edit workflow runs."
            ),
            extra={"base_workflow": str(self._config.base_workflow)},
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

    def edit_image(
        self,
        *,
        image_bytes: bytes,
        image_filename: str | None,
        prompt: str,
        negative_prompt: str | None = None,
        seed: int | None = None,
        steps: int | None = None,
        cfg: float | None = None,
        denoise: float | None = None,
        megapixels: float | None = None,
        batch_size: int | None = None,
        filename_prefix: str | None = None,
        return_files: bool = True,
        timeout: float | None = None,
    ) -> dict[str, object]:
        if denoise is not None:
            raise ValueError("flux2-klein does not support denoise; use megapixels/cfg/steps")
        staged_input, staged_path = self._stage_input(image_bytes, image_filename)
        try:
            parameters = {
                "prompt": prompt,
                "negative_prompt": self._config.negative_prompt
                if negative_prompt is None
                else negative_prompt,
                "seed": _seed() if seed is None else seed,
                "steps": self._config.steps if steps is None else steps,
                "cfg": self._config.cfg if cfg is None else cfg,
                "megapixels": self._config.megapixels if megapixels is None else megapixels,
                "batch_size": self._config.batch_size if batch_size is None else batch_size,
                "filename_prefix": self._config.filename_prefix
                if filename_prefix is None
                else filename_prefix,
                "staged_input": staged_input,
            }
            workflow = self._patched_workflow(parameters)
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
                "parameters": parameters,
                "outputs": outputs,
            }
        finally:
            staged_path.unlink(missing_ok=True)

    def _patched_workflow(self, parameters: dict[str, Any]) -> dict[str, Any]:
        workflow = copy.deepcopy(_load_workflow(self._config.base_workflow))
        workflow["13"]["inputs"] = {"image": parameters["staged_input"], "upload": "image"}
        workflow["14"]["inputs"]["megapixels"] = float(parameters["megapixels"])
        workflow["16"]["inputs"]["text"] = parameters["prompt"]
        workflow["17"]["inputs"]["text"] = parameters["negative_prompt"]
        workflow["21"]["inputs"]["cfg"] = float(parameters["cfg"])
        workflow["23"]["inputs"]["steps"] = int(parameters["steps"])
        workflow["24"]["inputs"]["batch_size"] = int(parameters["batch_size"])
        workflow["25"]["inputs"]["noise_seed"] = int(parameters["seed"])
        workflow["28"]["inputs"]["filename_prefix"] = parameters["filename_prefix"]
        return workflow

    def _stage_input(self, image_bytes: bytes, image_filename: str | None) -> tuple[str, Path]:
        if not image_bytes:
            raise ValueError("image upload is empty")
        suffix = _image_suffix(image_filename)
        relative = Path(self._config.input_subdir) / f"{uuid.uuid4().hex}{suffix}"
        destination = self._config.input_root / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(image_bytes)
        return relative.as_posix(), destination

    def _load_client(self) -> Any:
        if self._client is None:
            comfy_config = replace(
                ComfyUIWorkflowConfig(),
                server=self._config.server,
                windows_bridge=self._config.windows_bridge,
                scripts_root=self._config.scripts_root,
                input_root=self._config.input_root,
                timeout=self._config.timeout,
                poll_interval=self._config.poll_interval,
            )
            if self._client_factory is not None:
                self._client = self._client_factory(comfy_config)
            else:
                self._client = ComfyUIClient(comfy_config)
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


def _load_workflow(path: Path) -> dict[str, Any]:
    with open(path, encoding="utf-8") as file:
        workflow = json.load(file)
    if not isinstance(workflow, dict):
        raise TypeError(f"Flux2 Klein workflow must be a JSON object: {path}")
    return workflow


def _image_suffix(filename: str | None) -> str:
    suffix = Path(filename or "upload.png").suffix.lower()
    if suffix in {".png", ".jpg", ".jpeg", ".webp"}:
        return suffix
    return ".png"


def _seed() -> int:
    return random.SystemRandom().randint(0, 2**63 - 1)
