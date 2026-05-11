from __future__ import annotations

from serverfactory.providers.base import ModelMetadata, ProviderBase


class UnknownModelError(KeyError):
    def __init__(self, model_id: str) -> None:
        self.model_id = model_id
        super().__init__(f"Unknown model: {model_id}")


class ModelRegistry:
    def __init__(self) -> None:
        self._providers: dict[str, ProviderBase] = {}

    def register(self, provider: ProviderBase) -> None:
        model_id = provider.metadata.id
        if model_id in self._providers:
            raise ValueError(f"Model '{model_id}' is already registered.")
        self._providers[model_id] = provider

    def get(self, model_id: str) -> ProviderBase:
        try:
            return self._providers[model_id]
        except KeyError as exc:
            raise UnknownModelError(model_id) from exc

    def list_models(self, modality: str | None = None) -> list[ModelMetadata]:
        models = [provider.metadata for provider in self._providers.values()]
        if modality is not None:
            models = [model for model in models if model.modality == modality]
        return sorted(models, key=lambda model: model.id)
