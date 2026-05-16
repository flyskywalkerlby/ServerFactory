from pathlib import Path

from serverfactory.config import Settings
from serverfactory.main import build_default_registry, create_default_app, load_settings_from_env


def test_build_default_registry_registers_local_audio_models() -> None:
    registry = build_default_registry(Settings())

    assert [model.id for model in registry.list_models()] == [
        "comfyui-workflow",
        "faster-whisper-large-v3",
        "indextts2",
        "ltx23-video",
        "sam3-image",
        "voxcpm2-tts",
        "zimage-i2i",
        "zimage-t2i",
    ]
    assert all(model.loaded is False for model in registry.list_models())


def test_create_default_app_can_be_imported_without_loading_models() -> None:
    app = create_default_app(Settings())

    assert app.title == "ServerFactory"


def test_load_settings_from_env_applies_api_token_override(monkeypatch) -> None:
    monkeypatch.setenv("SERVERFACTORY_API_TOKEN", "env-secret")
    monkeypatch.delenv("SERVERFACTORY_CONFIG", raising=False)

    settings = load_settings_from_env()

    assert settings.api_token == "env-secret"


def test_load_settings_from_env_token_overrides_config(monkeypatch, tmp_path: Path) -> None:
    config_path = tmp_path / "serverfactory.yaml"
    config_path.write_text("api_token: file-secret\n", encoding="utf-8")
    monkeypatch.setenv("SERVERFACTORY_CONFIG", str(config_path))
    monkeypatch.setenv("SERVERFACTORY_API_TOKEN", "env-secret")

    settings = load_settings_from_env()

    assert settings.api_token == "env-secret"
