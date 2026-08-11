from __future__ import annotations

from pathlib import Path

from serverfactory.config import (
    ComfyUIWorkflowConfig,
    FasterWhisperConfig,
    Flux2KleinConfig,
    IndexTTS2Config,
    LTX23VideoConfig,
    Sam3ImageConfig,
    VoxCPM2Config,
    ZImageI2IConfig,
    ZImageT2IConfig,
)
from serverfactory.providers.comfyui_workflow import ComfyUIWorkflowProvider
from serverfactory.providers.faster_whisper import FasterWhisperProvider
from serverfactory.providers.flux2_klein import Flux2KleinProvider
from serverfactory.providers.indextts2 import IndexTTS2Provider
from serverfactory.providers.ltx23_video import LTX23VideoProvider
from serverfactory.providers.sam3_image import Sam3ImageProvider
from serverfactory.providers.voxcpm2 import VoxCPM2Provider
from serverfactory.providers.zimage_i2i import ZImageI2IProvider
from serverfactory.providers.zimage_t2i import ZImageT2IProvider


class FakeComfyClient:
    def __init__(self) -> None:
        self.free_calls = 0

    def free_memory(self) -> dict[str, object]:
        self.free_calls += 1
        return {
            "ok": True,
            "backend": "comfyui",
            "action": "free_memory",
        }


class FakeIndexTTS2Worker:
    pid = 1234

    def __init__(self) -> None:
        self.close_calls = 0
        self.alive = True

    @property
    def is_alive(self) -> bool:
        return self.alive

    def close(self) -> None:
        self.close_calls += 1
        self.alive = False


def test_voxcpm2_unload_clears_loaded_model() -> None:
    provider = VoxCPM2Provider(VoxCPM2Config(path=Path("/models/tts")))
    provider._model = object()

    result = provider.unload()

    assert provider.metadata.loaded is False
    assert result == {
        "ok": True,
        "backend": "voxcpm",
        "action": "unload",
        "loaded_before": True,
        "loaded_after": False,
    }


def test_faster_whisper_unload_clears_loaded_model() -> None:
    provider = FasterWhisperProvider(FasterWhisperConfig(path=Path("/models/asr")))
    provider._model = object()

    result = provider.unload()

    assert provider.metadata.loaded is False
    assert result == {
        "ok": True,
        "backend": "faster-whisper",
        "action": "unload",
        "loaded_before": True,
        "loaded_after": False,
    }


def test_sam3_image_unload_clears_loaded_processor() -> None:
    provider = Sam3ImageProvider(
        Sam3ImageConfig(checkpoint=Path("/models/sam3.pt"), upstream_root=Path("/vendor/sam3"))
    )
    provider._processor = object()

    result = provider.unload()

    assert provider.metadata.loaded is False
    assert result == {
        "ok": True,
        "backend": "sam3",
        "action": "unload",
        "loaded_before": True,
        "loaded_after": False,
    }


def test_indextts2_unload_is_noop_when_subprocess_runtime_has_no_loaded_model() -> None:
    provider = IndexTTS2Provider(IndexTTS2Config(path=Path("/models/index"), runtime="subprocess"))

    result = provider.unload()

    assert result == {
        "ok": True,
        "backend": "indextts2",
        "action": "noop",
        "loaded_before": False,
        "loaded_after": False,
    }


def test_indextts2_unload_clears_in_process_model() -> None:
    provider = IndexTTS2Provider(IndexTTS2Config(path=Path("/models/index"), runtime="in_process"))
    provider._model = object()

    result = provider.unload()

    assert provider.metadata.loaded is False
    assert result == {
        "ok": True,
        "backend": "indextts2",
        "action": "unload",
        "loaded_before": True,
        "loaded_after": False,
    }


def test_indextts2_unload_closes_worker_runtime() -> None:
    fake_worker = FakeIndexTTS2Worker()
    provider = IndexTTS2Provider(IndexTTS2Config(path=Path("/models/index"), runtime="worker"))
    provider._worker = fake_worker

    result = provider.unload()

    assert fake_worker.close_calls == 1
    assert provider.metadata.loaded is False
    assert result == {
        "ok": True,
        "backend": "indextts2",
        "action": "unload",
        "loaded_before": True,
        "loaded_after": False,
    }


def test_comfyui_workflow_unload_calls_shared_comfyui_free() -> None:
    fake_client = FakeComfyClient()
    provider = ComfyUIWorkflowProvider(
        ComfyUIWorkflowConfig(),
        client_factory=lambda cfg: fake_client,
    )
    provider._client = fake_client

    result = provider.unload()

    assert fake_client.free_calls == 1
    assert result == {
        "ok": True,
        "backend": "comfyui",
        "action": "free_memory",
        "loaded_before": True,
        "loaded_after": False,
    }


def test_zimage_t2i_unload_calls_shared_comfyui_free(tmp_path: Path) -> None:
    fake_client = FakeComfyClient()
    provider = ZImageT2IProvider(
        ZImageT2IConfig(base_workflow=tmp_path / "zimage.json"),
        client_factory=lambda cfg: fake_client,
    )
    provider._client = fake_client

    result = provider.unload()

    assert fake_client.free_calls == 1
    assert result == {
        "ok": True,
        "backend": "comfyui",
        "action": "free_memory",
        "loaded_before": True,
        "loaded_after": False,
    }


def test_zimage_i2i_unload_calls_shared_comfyui_free(tmp_path: Path) -> None:
    fake_client = FakeComfyClient()
    provider = ZImageI2IProvider(
        ZImageI2IConfig(base_workflow=tmp_path / "zimage.json"),
        client_factory=lambda cfg: fake_client,
    )
    provider._client = fake_client

    result = provider.unload()

    assert fake_client.free_calls == 1
    assert result == {
        "ok": True,
        "backend": "comfyui",
        "action": "free_memory",
        "loaded_before": True,
        "loaded_after": False,
    }


def test_flux2_klein_unload_calls_shared_comfyui_free(tmp_path: Path) -> None:
    fake_client = FakeComfyClient()
    provider = Flux2KleinProvider(
        Flux2KleinConfig(base_workflow=tmp_path / "flux2-klein.json"),
        client_factory=lambda cfg: fake_client,
    )
    provider._client = fake_client

    result = provider.unload()

    assert fake_client.free_calls == 1
    assert result == {
        "ok": True,
        "backend": "comfyui",
        "action": "free_memory",
        "loaded_before": True,
        "loaded_after": False,
    }


def test_ltx23_video_unload_calls_shared_comfyui_free(tmp_path: Path) -> None:
    fake_client = FakeComfyClient()
    provider = LTX23VideoProvider(
        LTX23VideoConfig(
            base_workflow=tmp_path / "ltx23.json",
            vendor_root=tmp_path / "ltx23",
        ),
        client_factory=lambda cfg: fake_client,
    )
    provider._client = fake_client

    result = provider.unload()

    assert fake_client.free_calls == 1
    assert result == {
        "ok": True,
        "backend": "comfyui",
        "action": "free_memory",
        "loaded_before": True,
        "loaded_after": False,
    }
