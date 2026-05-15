from __future__ import annotations

import io
from pathlib import Path

import torch
from PIL import Image

from serverfactory.config import Sam3ImageConfig
from serverfactory.providers.sam3_image import Sam3ImageProvider


class FakeSam3Processor:
    def __init__(self) -> None:
        self.images = []
        self.prompts = []
        self.thresholds = []

    def set_image(self, image):
        self.images.append(image)
        return {"image": image}

    def set_confidence_threshold(self, threshold: float, state=None):
        self.thresholds.append({"threshold": threshold, "state": state})
        return state

    def set_text_prompt(self, prompt: str, state):
        self.prompts.append({"prompt": prompt, "state": state})
        return {
            "masks": torch.tensor([[[[1, 0], [0, 1]]]], dtype=torch.bool),
            "boxes": torch.tensor([[0.0, 0.0, 1.0, 1.0]], dtype=torch.float32),
            "scores": torch.tensor([0.875], dtype=torch.float32),
        }


def _png_bytes() -> bytes:
    image = Image.new("RGB", (2, 2), "white")
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()


def test_sam3_image_provider_lazy_loads_and_returns_segments(tmp_path: Path) -> None:
    fake_processor = FakeSam3Processor()
    load_calls = []
    provider = Sam3ImageProvider(
        Sam3ImageConfig(
            checkpoint=tmp_path / "sam3.pt",
            upstream_root=tmp_path / "sam3_upstream",
            device="cpu",
            resolution=1008,
            confidence_threshold=0.35,
            use_autocast=False,
        ),
        processor_loader=lambda cfg: load_calls.append(cfg) or fake_processor,
    )

    assert provider.metadata.id == "sam3-image"
    assert provider.metadata.modality == "vision"
    assert provider.metadata.loaded is False

    result = provider.segment_image(_png_bytes(), prompt="doctor", confidence_threshold=0.42)

    assert provider.metadata.loaded is True
    assert len(load_calls) == 1
    assert result["width"] == 2
    assert result["height"] == 2
    assert result["count"] == 1
    assert fake_processor.images[0].size == (2, 2)
    assert fake_processor.prompts[0]["prompt"] == "doctor"
    assert fake_processor.thresholds[0]["threshold"] == 0.42
    segment = result["segments"][0]
    assert segment["index"] == 0
    assert segment["score"] == 0.875
    assert segment["box"] == [0.0, 0.0, 1.0, 1.0]
    mask = Image.open(io.BytesIO(segment["mask_png"]))
    assert mask.mode == "L"
    assert mask.size == (2, 2)
    assert list(mask.tobytes()) == [255, 0, 0, 255]


def test_sam3_image_provider_load_preloads_processor_without_segmenting(tmp_path: Path) -> None:
    fake_processor = FakeSam3Processor()
    load_calls = []
    provider = Sam3ImageProvider(
        Sam3ImageConfig(
            checkpoint=tmp_path / "sam3.pt",
            upstream_root=tmp_path / "sam3_upstream",
            device="cpu",
            use_autocast=False,
        ),
        processor_loader=lambda cfg: load_calls.append(cfg) or fake_processor,
    )

    result = provider.load()

    assert provider.metadata.loaded is True
    assert load_calls == [provider._config]
    assert fake_processor.images == []
    assert fake_processor.prompts == []
    assert result == {
        "ok": True,
        "backend": "sam3",
        "action": "load",
        "loaded_before": False,
        "loaded_after": True,
        "load_scope": "model",
    }


def test_sam3_image_provider_health_reports_paths(tmp_path: Path) -> None:
    checkpoint = tmp_path / "sam3.pt"
    upstream = tmp_path / "sam3_upstream"
    checkpoint.write_bytes(b"checkpoint")
    upstream.mkdir()
    provider = Sam3ImageProvider(
        Sam3ImageConfig(checkpoint=checkpoint, upstream_root=upstream, device="cpu")
    )

    assert provider.health() == {
        "ok": True,
        "checkpoint": str(checkpoint),
        "checkpoint_exists": True,
        "upstream_root": str(upstream),
        "upstream_root_exists": True,
        "device": "cpu",
        "loaded": False,
    }
