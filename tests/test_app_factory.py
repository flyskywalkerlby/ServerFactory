from pathlib import Path

from serverfactory.config import Settings
from serverfactory.help import build_help_payload
from serverfactory.main import build_default_registry, create_default_app, load_settings_from_env


def test_build_default_registry_registers_local_audio_models() -> None:
    registry = build_default_registry(Settings())

    assert [model.id for model in registry.list_models()] == [
        "blender-python",
        "comfyui-workflow",
        "faster-whisper-large-v3",
        "flux2-klein",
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


def test_default_help_documents_voxcpm2_multipart_reference_audio() -> None:
    settings = Settings()
    registry = build_default_registry(settings)

    payload = build_help_payload(settings, registry)
    models = {model["id"]: model for model in payload["models"]}
    enhanced = models["voxcpm2-tts"]["usage"]["enhanced_endpoint"]

    assert enhanced["endpoint"] == "/v1/audio/speech/voxcpm2"
    assert enhanced["content_type"] == "multipart/form-data"
    assert enhanced["file_parameters"] == ["reference_audio", "prompt_audio"]
    assert any("runs/voxcpm2" in note for note in enhanced["notes"])


def test_default_help_documents_indextts2_multipart_prompt_sources() -> None:
    settings = Settings()
    registry = build_default_registry(settings)

    payload = build_help_payload(settings, registry)
    models = {model["id"]: model for model in payload["models"]}
    enhanced = models["indextts2"]["usage"]["enhanced_endpoint"]

    assert models["indextts2"]["usage"]["endpoint"] == "/v1/audio/speech/indextts2"
    assert models["indextts2"]["usage"]["required_parameters"] == [
        "model",
        "input",
    ]
    assert enhanced["endpoint"] == "/v1/audio/speech/indextts2"
    assert enhanced["content_type"] == "multipart/form-data"
    assert enhanced["speaker_prompt_parameters"] == ["prompt_audio", "prompt_wav"]
    assert enhanced["file_parameters"] == ["prompt_audio", "emo_audio"]
    assert "emotion" in enhanced["optional_parameters"]
    assert "calm" in enhanced["emotion_presets"]
    assert any("runs/indextts2" in note for note in enhanced["notes"])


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
