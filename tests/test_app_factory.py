from serverfactory.config import Settings
from serverfactory.main import build_default_registry, create_default_app


def test_build_default_registry_registers_local_audio_models() -> None:
    registry = build_default_registry(Settings())

    assert [model.id for model in registry.list_models()] == [
        "faster-whisper-large-v3",
        "voxcpm2-tts",
    ]
    assert all(model.loaded is False for model in registry.list_models())


def test_create_default_app_can_be_imported_without_loading_models() -> None:
    app = create_default_app(Settings())

    assert app.title == "ServerFactory"
