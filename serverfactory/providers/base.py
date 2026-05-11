from __future__ import annotations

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
