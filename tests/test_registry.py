import pytest

from serverfactory.providers.base import ModelMetadata, ProviderBase
from serverfactory.registry import ModelRegistry, UnknownModelError


class FakeProvider(ProviderBase):
    def __init__(self, model_id: str, modality: str) -> None:
        self._metadata = ModelMetadata(
            id=model_id,
            modality=modality,
            backend="fake",
            loaded=False,
        )

    @property
    def metadata(self) -> ModelMetadata:
        return self._metadata

    def health(self) -> dict[str, object]:
        return {"ok": True}


def test_registry_lists_registered_model_metadata() -> None:
    registry = ModelRegistry()
    registry.register(FakeProvider("fake-tts", "tts"))
    registry.register(FakeProvider("fake-asr", "asr"))

    assert [model.id for model in registry.list_models()] == ["fake-asr", "fake-tts"]
    assert [model.id for model in registry.list_models(modality="tts")] == ["fake-tts"]


def test_registry_returns_provider_by_model_id() -> None:
    registry = ModelRegistry()
    provider = FakeProvider("fake-tts", "tts")
    registry.register(provider)

    assert registry.get("fake-tts") is provider


def test_registry_rejects_duplicate_model_ids() -> None:
    registry = ModelRegistry()
    registry.register(FakeProvider("fake-tts", "tts"))

    with pytest.raises(ValueError, match="already registered"):
        registry.register(FakeProvider("fake-tts", "tts"))


def test_registry_raises_for_unknown_model() -> None:
    registry = ModelRegistry()

    with pytest.raises(UnknownModelError) as exc_info:
        registry.get("missing")

    assert exc_info.value.model_id == "missing"
