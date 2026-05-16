from __future__ import annotations

import base64
import copy
import importlib.util
import json
import random
import uuid
from dataclasses import replace
from pathlib import Path
from types import ModuleType
from typing import Any, Callable

from serverfactory.config import ComfyUIWorkflowConfig, LTX23VideoConfig
from serverfactory.providers.base import ModelMetadata, ProviderBase
from serverfactory.providers.comfyui_workflow import (
    ComfyUIClient,
    _comfyui_load_payload,
    _iter_history_files,
)


class LTX23VideoProvider(ProviderBase):
    def __init__(
        self,
        config: LTX23VideoConfig,
        *,
        model_id: str = "ltx23-video",
        client_factory: Callable[[ComfyUIWorkflowConfig], Any] | None = None,
        workflow_builder: Callable[..., dict[str, Any]] | None = None,
        frame_counter: Callable[[int, float], int] | None = None,
    ) -> None:
        self._config = config
        self._model_id = model_id
        self._client_factory = client_factory
        self._workflow_builder = workflow_builder
        self._frame_counter = frame_counter
        self._client: Any | None = None
        self._workflow_module: ModuleType | None = None

    @property
    def metadata(self) -> ModelMetadata:
        return ModelMetadata(
            id=self._model_id,
            modality="video",
            backend="comfyui-ltx23",
            loaded=self._client is not None,
            description="LTX2.3 video generation through fixed ComfyUI",
            defaults={
                "width": self._config.width,
                "height": self._config.height,
                "fps": self._config.fps,
                "seconds": self._config.seconds,
                "steps": self._config.steps,
                "server": self._config.server,
                "upload": "optional multipart/form-data images files",
                "max_images": 5,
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
            "ok": self._config.base_workflow.exists()
            and self._config.vendor_root.exists()
            and scripts_ok,
            "base_workflow": str(self._config.base_workflow),
            "base_workflow_exists": self._config.base_workflow.exists(),
            "vendor_root": str(self._config.vendor_root),
            "vendor_root_exists": self._config.vendor_root.exists(),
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
        resolved_frames = self._compute_frames(self._config.seconds, self._config.fps)
        self._build_workflow(
            _load_workflow(self._config.base_workflow),
            {
                "positive_prompt": "serverfactory preload check",
                "negative_prompt": self._config.negative_prompt,
                "generate_frames": int(resolved_frames),
                "fps": float(self._config.fps),
                "width": int(self._config.width),
                "height": int(self._config.height),
                "seed": 1,
                "steps": int(self._config.steps),
                "filename_prefix": self._config.filename_prefix,
                "images": [],
            },
        )
        readiness = self._ensure_backend_ready(loaded_before=loaded_before)
        return _comfyui_load_payload(
            backend="comfyui-ltx23",
            loaded_before=loaded_before,
            loaded_after=self._client is not None,
            readiness=readiness,
            note=(
                "ComfyUI backend is ready; LTX2.3 weights load when a video "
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

    def generate_video(
        self,
        *,
        positive_prompt: str,
        negative_prompt: str | None = None,
        seconds: int | None = None,
        frames: int | None = None,
        fps: float | None = None,
        width: int | None = None,
        height: int | None = None,
        seed: int | None = None,
        steps: int | None = None,
        filename_prefix: str | None = None,
        images: list[dict[str, Any]] | None = None,
        return_files: bool = True,
        timeout: float | None = None,
    ) -> dict[str, object]:
        resolved_seconds = self._config.seconds if seconds is None else seconds
        resolved_fps = self._config.fps if fps is None else fps
        resolved_frames = (
            self._compute_frames(resolved_seconds, resolved_fps) if frames is None else frames
        )
        staged_images, staged_paths = self._stage_images(images or [], int(resolved_frames))
        parameters = {
            "positive_prompt": positive_prompt,
            "negative_prompt": self._config.negative_prompt
            if negative_prompt is None
            else negative_prompt,
            "frames": int(resolved_frames),
            "fps": float(resolved_fps),
            "width": self._config.width if width is None else int(width),
            "height": self._config.height if height is None else int(height),
            "seed": _seed() if seed is None else int(seed),
            "steps": self._config.steps if steps is None else int(steps),
            "filename_prefix": self._config.filename_prefix
            if filename_prefix is None
            else filename_prefix,
        }
        if staged_images:
            parameters["images"] = staged_images
        try:
            segment = {
                "positive_prompt": parameters["positive_prompt"],
                "negative_prompt": parameters["negative_prompt"],
                "generate_frames": parameters["frames"],
                "fps": parameters["fps"],
                "width": parameters["width"],
                "height": parameters["height"],
                "seed": parameters["seed"],
                "steps": parameters["steps"],
                "filename_prefix": parameters["filename_prefix"],
                "images": staged_images,
            }
            workflow = self._build_workflow(_load_workflow(self._config.base_workflow), segment)
            _reapply_keyframes_after_latent_upsample(workflow)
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
            for staged_path in staged_paths:
                staged_path.unlink(missing_ok=True)

    def _build_workflow(
        self, raw_workflow: dict[str, Any], segment: dict[str, Any]
    ) -> dict[str, Any]:
        if self._workflow_builder is not None:
            return self._workflow_builder(
                raw_workflow=raw_workflow,
                segment=segment,
                enable_audio_input=False,
            )
        module = self._load_workflow_module()
        return module.build_ltx_workflow(
            raw_workflow=raw_workflow,
            segment=segment,
            enable_audio_input=False,
        )

    def _compute_frames(self, seconds: int, fps: float) -> int:
        if self._frame_counter is not None:
            return int(self._frame_counter(seconds, fps))
        module = self._load_workflow_module()
        return int(module.compute_ltx_length_frames(seconds=int(seconds), fps=float(fps)))

    def _load_workflow_module(self) -> ModuleType:
        if self._workflow_module is None:
            module_path = self._config.vendor_root / "workflow.py"
            spec = importlib.util.spec_from_file_location("serverfactory_ltx23_workflow", module_path)
            if spec is None or spec.loader is None:
                raise ImportError(f"Cannot load LTX2.3 workflow module: {module_path}")
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            self._workflow_module = module
        return self._workflow_module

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

    def _stage_images(
        self, images: list[dict[str, Any]], frame_count: int
    ) -> tuple[list[dict[str, object]], list[Path]]:
        if not images:
            return [], []
        if len(images) > 5:
            raise ValueError("LTX2.3 supports at most 5 images")

        default_frames = _default_image_frames(len(images), frame_count)
        staged_images: list[dict[str, object]] = []
        staged_paths: list[Path] = []
        try:
            for index, image in enumerate(images):
                image_bytes = image.get("image_bytes", image.get("bytes"))
                if not isinstance(image_bytes, bytes) or not image_bytes:
                    raise ValueError(f"image upload {index + 1} is empty")

                frame = int(image.get("frame", default_frames[index]))
                if frame < 0 or frame >= frame_count:
                    raise ValueError(
                        f"image frame {index + 1} must be between 0 and "
                        f"{frame_count - 1}, got {frame}"
                    )

                strength = float(image.get("strength", 0.8))
                if strength < 0 or strength > 1:
                    raise ValueError(
                        f"image strength {index + 1} must be between 0 and 1, got {strength}"
                    )

                filename = image.get("image_filename", image.get("filename"))
                suffix = _image_suffix(str(filename) if filename is not None else None)
                relative = Path(self._config.input_subdir) / f"{uuid.uuid4().hex}{suffix}"
                destination = self._config.input_root / relative
                destination.parent.mkdir(parents=True, exist_ok=True)
                destination.write_bytes(image_bytes)
                staged_paths.append(destination)
                staged_images.append(
                    {
                        "path": relative.as_posix(),
                        "frame": frame,
                        "strength": strength,
                    }
                )
        except Exception:
            for staged_path in staged_paths:
                staged_path.unlink(missing_ok=True)
            raise
        return staged_images, staged_paths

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
    if isinstance(workflow, dict) and isinstance(workflow.get("prompt"), dict):
        return workflow["prompt"]
    if not isinstance(workflow, dict):
        raise TypeError(f"LTX2.3 workflow must be a JSON object: {path}")
    return workflow


def _image_suffix(filename: str | None) -> str:
    suffix = Path(filename or "upload.png").suffix.lower()
    if suffix in {".png", ".jpg", ".jpeg", ".webp"}:
        return suffix
    return ".png"


def _default_image_frames(image_count: int, frame_count: int) -> list[int]:
    if image_count <= 0:
        return []
    if image_count == 1:
        return [0]
    return [
        int(round(index * (frame_count - 1) / (image_count - 1)))
        for index in range(image_count)
    ]


def _seed() -> int:
    return random.SystemRandom().randint(0, 2**63 - 1)


def _reapply_keyframes_after_latent_upsample(workflow: dict[str, Any]) -> None:
    first_stage = _ltx_inplace_inputs(workflow, "165")
    upsample_stage = _ltx_inplace_inputs(workflow, "166")
    if first_stage is None or upsample_stage is None:
        return

    try:
        image_count = int(first_stage.get("num_images", "0"))
    except (TypeError, ValueError):
        return
    if image_count < 2:
        return

    for key in list(upsample_stage):
        if key.startswith(
            ("num_images.image_", "num_images.index_", "num_images.strength_")
        ):
            upsample_stage.pop(key, None)

    upsample_stage["num_images"] = str(image_count)
    for key, value in first_stage.items():
        if key.startswith(
            ("num_images.image_", "num_images.index_", "num_images.strength_")
        ):
            upsample_stage[key] = copy.deepcopy(value)


def _ltx_inplace_inputs(workflow: dict[str, Any], node_id: str) -> dict[str, Any] | None:
    node = workflow.get(node_id)
    if not isinstance(node, dict):
        return None
    if node.get("class_type") != "LTXVImgToVideoInplaceKJ":
        return None
    inputs = node.get("inputs")
    if not isinstance(inputs, dict):
        return None
    return inputs
