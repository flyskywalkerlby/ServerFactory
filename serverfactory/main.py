from __future__ import annotations

import os
from dataclasses import replace
from pathlib import Path

import uvicorn
from fastapi import FastAPI

from serverfactory.api import create_app
from serverfactory.config import Settings, load_config
from serverfactory.providers.blender_python import BlenderPythonProvider
from serverfactory.providers.comfyui_workflow import ComfyUIWorkflowProvider
from serverfactory.providers.faster_whisper import FasterWhisperProvider
from serverfactory.providers.flux2_klein import Flux2KleinProvider
from serverfactory.providers.indextts2 import IndexTTS2Provider
from serverfactory.providers.ltx23_video import LTX23VideoProvider
from serverfactory.providers.sam3_image import Sam3ImageProvider
from serverfactory.providers.voxcpm2 import VoxCPM2Provider
from serverfactory.providers.zimage_i2i import ZImageI2IProvider
from serverfactory.providers.zimage_t2i import ZImageT2IProvider
from serverfactory.registry import ModelRegistry


def load_settings_from_env() -> Settings:
    config_path = os.getenv("SERVERFACTORY_CONFIG")
    settings = load_config(Path(config_path)) if config_path else load_config(None)
    api_token = os.getenv("SERVERFACTORY_API_TOKEN")
    if api_token:
        settings = replace(settings, api_token=api_token)
    return settings


def build_default_registry(settings: Settings) -> ModelRegistry:
    registry = ModelRegistry()
    registry.register(BlenderPythonProvider(settings.models.blender_python))
    registry.register(ComfyUIWorkflowProvider(settings.models.comfyui_workflow))
    registry.register(FasterWhisperProvider(settings.models.faster_whisper_large_v3))
    registry.register(Flux2KleinProvider(settings.models.flux2_klein))
    registry.register(IndexTTS2Provider(settings.models.indextts2))
    registry.register(LTX23VideoProvider(settings.models.ltx23_video))
    registry.register(Sam3ImageProvider(settings.models.sam3_image))
    registry.register(VoxCPM2Provider(settings.models.voxcpm2_tts))
    registry.register(ZImageI2IProvider(settings.models.zimage_i2i))
    registry.register(ZImageT2IProvider(settings.models.zimage_t2i))
    return registry


def create_default_app(settings: Settings | None = None) -> FastAPI:
    resolved_settings = settings or load_settings_from_env()
    return create_app(resolved_settings, build_default_registry(resolved_settings))


app = create_default_app()


def main() -> None:
    settings = load_settings_from_env()
    uvicorn.run(create_default_app(settings), host=settings.host, port=settings.port)


if __name__ == "__main__":
    main()
