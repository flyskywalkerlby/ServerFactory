from __future__ import annotations

import io
import os
import sys
from contextlib import nullcontext
from pathlib import Path
from threading import Lock
from typing import Any, Callable

import numpy as np
from PIL import Image

from serverfactory.config import Sam3ImageConfig
from serverfactory.providers.base import ModelMetadata, ProviderBase, release_python_memory


class Sam3ImageProvider(ProviderBase):
    def __init__(
        self,
        config: Sam3ImageConfig,
        *,
        model_id: str = "sam3-image",
        processor_loader: Callable[[Sam3ImageConfig], Any] | None = None,
    ) -> None:
        self._config = config
        self._model_id = model_id
        self._processor_loader = processor_loader
        self._processor: Any | None = None
        self._lock = Lock()

    @property
    def metadata(self) -> ModelMetadata:
        return ModelMetadata(
            id=self._model_id,
            modality="vision",
            backend="sam3",
            loaded=self._processor is not None,
            description="Local SAM3 static image text-prompt segmentation model",
            defaults={
                "resolution": self._config.resolution,
                "confidence_threshold": self._config.confidence_threshold,
                "response_mask_format": "png_base64",
            },
        )

    def health(self) -> dict[str, object]:
        return {
            "ok": self._config.checkpoint.exists() and self._config.upstream_root.exists(),
            "checkpoint": str(self._config.checkpoint),
            "checkpoint_exists": self._config.checkpoint.exists(),
            "upstream_root": str(self._config.upstream_root),
            "upstream_root_exists": self._config.upstream_root.exists(),
            "device": self._config.device,
            "loaded": self._processor is not None,
        }

    def load(self) -> dict[str, object]:
        with self._lock:
            loaded_before = self._processor is not None
            self._load_processor()
            return {
                "ok": True,
                "backend": "sam3",
                "action": "load",
                "loaded_before": loaded_before,
                "loaded_after": self._processor is not None,
                "load_scope": "model",
            }

    def unload(self) -> dict[str, object]:
        with self._lock:
            loaded_before = self._processor is not None
            self._processor = None
            release_python_memory()
            return {
                "ok": True,
                "backend": "sam3",
                "action": "unload" if loaded_before else "noop",
                "loaded_before": loaded_before,
                "loaded_after": self._processor is not None,
            }

    def segment_image(
        self,
        image_bytes: bytes,
        *,
        prompt: str,
        confidence_threshold: float | None = None,
    ) -> dict[str, object]:
        image = Image.open(io.BytesIO(image_bytes)).convert("RGB")

        with self._lock:
            processor = self._load_processor()
            with self._autocast_context():
                state = processor.set_image(image)
                if confidence_threshold is not None:
                    state = processor.set_confidence_threshold(confidence_threshold, state=state)
                state = processor.set_text_prompt(prompt=prompt, state=state)

        masks = _squeeze_masks(state["masks"])
        boxes = state["boxes"]
        scores = state["scores"]
        segments = []
        for index in range(_length(scores)):
            score = float(_to_list(scores[index]))
            box = [float(value) for value in _to_list(boxes[index])]
            segments.append(
                {
                    "index": index,
                    "score": score,
                    "box": box,
                    "mask_png": _mask_to_png_bytes(masks[index]),
                }
            )

        return {
            "width": image.width,
            "height": image.height,
            "count": len(segments),
            "segments": segments,
        }

    def _load_processor(self) -> Any:
        if self._processor is None:
            if self._processor_loader is not None:
                self._processor = self._processor_loader(self._config)
            else:
                self._ensure_upstream_path()
                os.environ.setdefault("USE_PERFLIB", "1")
                from sam3.model.sam3_image_processor import Sam3Processor
                from sam3.model_builder import build_sam3_image_model

                model = build_sam3_image_model(
                    checkpoint_path=str(self._config.checkpoint),
                    load_from_HF=False,
                    device=self._config.device,
                    eval_mode=True,
                    compile=False,
                )
                self._processor = Sam3Processor(
                    model,
                    resolution=self._config.resolution,
                    device=self._config.device,
                    confidence_threshold=self._config.confidence_threshold,
                )
        return self._processor

    def _ensure_upstream_path(self) -> None:
        upstream = str(self._config.upstream_root)
        if upstream not in sys.path:
            sys.path.insert(0, upstream)

    def _autocast_context(self) -> Any:
        if not self._config.use_autocast or not self._config.device.startswith("cuda"):
            return nullcontext()

        import torch

        return torch.autocast(device_type="cuda", dtype=torch.bfloat16)


def _squeeze_masks(masks: Any) -> Any:
    if hasattr(masks, "dim") and masks.dim() == 4 and masks.shape[1] == 1:
        return masks.squeeze(1)
    return masks


def _mask_to_png_bytes(mask: Any) -> bytes:
    if hasattr(mask, "detach"):
        array = mask.detach().cpu().numpy()
    else:
        array = np.asarray(mask)
    array = array.astype(np.uint8) * 255
    buffer = io.BytesIO()
    Image.fromarray(array, mode="L").save(buffer, format="PNG")
    return buffer.getvalue()


def _to_list(value: Any) -> Any:
    if hasattr(value, "detach"):
        value = value.detach().cpu()
    if hasattr(value, "tolist"):
        return value.tolist()
    return value


def _length(value: Any) -> int:
    if hasattr(value, "shape"):
        return int(value.shape[0])
    return len(value)
