from __future__ import annotations

import base64
import copy
import json
import random
from dataclasses import replace
from typing import Any, Callable

from serverfactory.config import ComfyUIWorkflowConfig, ZImageT2IConfig
from serverfactory.providers.base import ModelMetadata, ProviderBase
from serverfactory.providers.comfyui_workflow import (
    ComfyUIClient,
    _comfyui_load_payload,
    _iter_history_files,
)


class ZImageT2IProvider(ProviderBase):
    def __init__(
        self,
        config: ZImageT2IConfig,
        *,
        model_id: str = "zimage-t2i",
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
            modality="image-generation",
            backend="comfyui-zimage",
            loaded=self._client is not None,
            description="ZImage text-to-image generation through fixed ComfyUI",
            defaults={
                "width": self._config.width,
                "height": self._config.height,
                "steps": self._config.steps,
                "cfg": self._config.cfg,
                "denoise": self._config.denoise,
                "batch_size": self._config.batch_size,
                "server": self._config.server,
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
            "loaded": self._client is not None,
        }

    def load(self) -> dict[str, object]:
        loaded_before = self._client is not None
        self._patched_workflow(
            {
                "prompt": "serverfactory preload check",
                "negative_prompt": self._config.negative_prompt,
                "width": self._config.width,
                "height": self._config.height,
                "seed": 1,
                "steps": self._config.steps,
                "cfg": self._config.cfg,
                "denoise": self._config.denoise,
                "batch_size": self._config.batch_size,
                "filename_prefix": self._config.filename_prefix,
            }
        )
        readiness = self._ensure_backend_ready(loaded_before=loaded_before)
        return _comfyui_load_payload(
            backend="comfyui-zimage",
            loaded_before=loaded_before,
            loaded_after=self._client is not None,
            readiness=readiness,
            note=(
                "ComfyUI backend is ready; ZImage weights load when an image "
                "generation workflow runs."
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

    def generate_image(
        self,
        *,
        prompt: str,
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
    ) -> dict[str, object]:
        parameters = {
            "prompt": prompt,
            "negative_prompt": self._config.negative_prompt
            if negative_prompt is None
            else negative_prompt,
            "width": self._config.width if width is None else width,
            "height": self._config.height if height is None else height,
            "seed": _seed() if seed is None else seed,
            "steps": self._config.steps if steps is None else steps,
            "cfg": self._config.cfg if cfg is None else cfg,
            "denoise": self._config.denoise if denoise is None else denoise,
            "batch_size": self._config.batch_size if batch_size is None else batch_size,
            "filename_prefix": self._config.filename_prefix
            if filename_prefix is None
            else filename_prefix,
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

    def _patched_workflow(self, parameters: dict[str, Any]) -> dict[str, Any]:
        workflow = copy.deepcopy(_load_workflow(self._config.base_workflow))
        workflow["14"]["inputs"]["text"] = parameters["prompt"]
        workflow["15"]["inputs"]["text"] = parameters["negative_prompt"]
        workflow["18"]["inputs"]["width"] = int(parameters["width"])
        workflow["18"]["inputs"]["height"] = int(parameters["height"])
        workflow["18"]["inputs"]["batch_size"] = int(parameters["batch_size"])
        workflow["19"]["inputs"]["seed"] = int(parameters["seed"])
        workflow["19"]["inputs"]["steps"] = int(parameters["steps"])
        workflow["19"]["inputs"]["cfg"] = float(parameters["cfg"])
        workflow["19"]["inputs"]["denoise"] = float(parameters["denoise"])
        workflow["22"]["inputs"]["filename_prefix"] = parameters["filename_prefix"]
        return workflow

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


def _load_workflow(path) -> dict[str, Any]:
    with open(path, encoding="utf-8") as file:
        workflow = json.load(file)
    if not isinstance(workflow, dict):
        raise TypeError(f"ZImage workflow must be a JSON object: {path}")
    return workflow


def _seed() -> int:
    return random.SystemRandom().randint(0, 2**63 - 1)
