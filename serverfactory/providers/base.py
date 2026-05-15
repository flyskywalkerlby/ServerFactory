from __future__ import annotations

import gc
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class ModelMetadata:
    id: str
    modality: str
    backend: str
    loaded: bool
    description: str | None = None
    defaults: dict[str, Any] = field(default_factory=dict)


class ProviderBase(ABC):
    @property
    @abstractmethod
    def metadata(self) -> ModelMetadata:
        raise NotImplementedError

    @abstractmethod
    def health(self) -> dict[str, object]:
        raise NotImplementedError

    def unload(self) -> dict[str, object]:
        loaded = self.metadata.loaded
        return {
            "ok": True,
            "backend": self.metadata.backend,
            "action": "noop",
            "loaded_before": loaded,
            "loaded_after": loaded,
        }

    def load(self) -> dict[str, object]:
        loaded = self.metadata.loaded
        return {
            "ok": True,
            "backend": self.metadata.backend,
            "action": "noop",
            "loaded_before": loaded,
            "loaded_after": loaded,
        }


def release_python_memory() -> None:
    gc.collect()
    try:
        import torch
    except Exception:
        return

    try:
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
            torch.cuda.ipc_collect()
    except Exception:
        return
