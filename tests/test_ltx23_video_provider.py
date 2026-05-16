from __future__ import annotations

import json
from pathlib import Path

from serverfactory.config import LTX23VideoConfig
from serverfactory.providers.ltx23_video import LTX23VideoProvider


class FakeComfyClient:
    def __init__(self) -> None:
        self.queued_prompts = []
        self.wait_calls = []
        self.fetch_calls = []
        self.free_calls = 0
        self.ensure_ready_calls = 0

    def ensure_ready(self):
        self.ensure_ready_calls += 1
        return {
            "ok": True,
            "backend": "comfyui",
            "action": "connect",
            "backend_started": False,
            "server": "http://comfy:8188",
        }

    def queue_prompt(self, prompt):
        self.queued_prompts.append(prompt)
        return "prompt-1"

    def wait(self, prompt_id: str, *, timeout: float, poll_interval: float):
        self.wait_calls.append(
            {"prompt_id": prompt_id, "timeout": timeout, "poll_interval": poll_interval}
        )
        return {
            "status": {"status_str": "success"},
            "outputs": {
                "161": {
                    "gifs": [
                        {
                            "filename": "V001_00001.mp4",
                            "subfolder": "serverfactory\\ltx23",
                            "type": "output",
                        }
                    ]
                }
            },
        }

    def fetch(self, item):
        self.fetch_calls.append(item)
        return b"fake-ltx23-mp4"

    def free_memory(self):
        self.free_calls += 1
        return {"ok": True, "backend": "comfyui", "action": "free_memory"}


def test_ltx23_video_provider_builds_prompt_only_workflow_and_returns_video(
    tmp_path: Path,
) -> None:
    base_workflow = tmp_path / "ltx23.json"
    base_workflow.write_text(json.dumps({"base": {"inputs": {}}}), encoding="utf-8")
    fake_client = FakeComfyClient()
    builder_calls = []

    def fake_builder(*, raw_workflow, segment, enable_audio_input=False):
        builder_calls.append(
            {
                "raw_workflow": raw_workflow,
                "segment": segment,
                "enable_audio_input": enable_audio_input,
            }
        )
        return {
            "161": {
                "class_type": "VHS_VideoCombine",
                "inputs": {"filename_prefix": segment["filename_prefix"]},
            }
        }

    provider = LTX23VideoProvider(
        LTX23VideoConfig(
            base_workflow=base_workflow,
            vendor_root=tmp_path / "vendor",
            server="http://comfy:8188",
            windows_bridge=False,
            scripts_root=tmp_path / "scripts",
            input_root=tmp_path / "input",
            timeout=7200.0,
            poll_interval=0.25,
            negative_prompt="default negative",
            width=1280,
            height=720,
            fps=30.0,
            seconds=3,
            steps=8,
            filename_prefix="serverfactory/ltx23",
        ),
        client_factory=lambda cfg: fake_client,
        workflow_builder=fake_builder,
        frame_counter=lambda seconds, fps: 89,
    )

    result = provider.generate_video(
        positive_prompt="cinematic shrine video",
        negative_prompt="low quality",
        seconds=3,
        fps=30.0,
        width=960,
        height=544,
        seed=12345,
        steps=10,
        filename_prefix="serverfactory/ltx23/test",
        return_files=True,
        timeout=33.0,
    )

    assert provider.metadata.id == "ltx23-video"
    assert provider.metadata.modality == "video"
    assert provider.metadata.loaded is True
    assert fake_client.ensure_ready_calls == 1
    assert builder_calls == [
        {
            "raw_workflow": {"base": {"inputs": {}}},
            "segment": {
                "positive_prompt": "cinematic shrine video",
                "negative_prompt": "low quality",
                "generate_frames": 89,
                "fps": 30.0,
                "width": 960,
                "height": 544,
                "seed": 12345,
                "steps": 10,
                "filename_prefix": "serverfactory/ltx23/test",
                "images": [],
            },
            "enable_audio_input": False,
        }
    ]
    assert fake_client.queued_prompts == [
        {
            "161": {
                "class_type": "VHS_VideoCombine",
                "inputs": {"filename_prefix": "serverfactory/ltx23/test"},
            }
        }
    ]
    assert fake_client.wait_calls == [
        {"prompt_id": "prompt-1", "timeout": 33.0, "poll_interval": 0.25}
    ]
    assert fake_client.fetch_calls == [
        {
            "node_id": "161",
            "output_kind": "gifs",
            "filename": "V001_00001.mp4",
            "subfolder": "serverfactory\\ltx23",
            "type": "output",
        }
    ]
    assert result == {
        "prompt_id": "prompt-1",
        "status": {"status_str": "success"},
        "parameters": {
            "positive_prompt": "cinematic shrine video",
            "negative_prompt": "low quality",
            "frames": 89,
            "fps": 30.0,
            "width": 960,
            "height": 544,
            "seed": 12345,
            "steps": 10,
            "filename_prefix": "serverfactory/ltx23/test",
        },
        "outputs": [
            {
                "node_id": "161",
                "kind": "gifs",
                "filename": "V001_00001.mp4",
                "subfolder": "serverfactory\\ltx23",
                "type": "output",
                "size_bytes": 14,
                "content_base64": "ZmFrZS1sdHgyMy1tcDQ=",
            }
        ],
    }


def test_ltx23_video_provider_stages_uploaded_images_for_i2v_workflow(
    tmp_path: Path,
) -> None:
    base_workflow = tmp_path / "ltx23.json"
    base_workflow.write_text(json.dumps({"base": {"inputs": {}}}), encoding="utf-8")
    fake_client = FakeComfyClient()
    builder_calls = []

    def fake_builder(*, raw_workflow, segment, enable_audio_input=False):
        builder_calls.append(
            {
                "raw_workflow": raw_workflow,
                "segment": segment,
                "enable_audio_input": enable_audio_input,
            }
        )
        return {
            "161": {
                "class_type": "VHS_VideoCombine",
                "inputs": {"filename_prefix": segment["filename_prefix"]},
            }
        }

    provider = LTX23VideoProvider(
        LTX23VideoConfig(
            base_workflow=base_workflow,
            vendor_root=tmp_path / "vendor",
            server="http://comfy:8188",
            windows_bridge=False,
            scripts_root=tmp_path / "scripts",
            input_root=tmp_path / "input",
            timeout=7200.0,
            poll_interval=0.25,
            negative_prompt="default negative",
            width=960,
            height=544,
            fps=30.0,
            seconds=3,
            steps=8,
            filename_prefix="serverfactory/ltx23",
        ),
        client_factory=lambda cfg: fake_client,
        workflow_builder=fake_builder,
        frame_counter=lambda seconds, fps: 89,
    )

    result = provider.generate_video(
        positive_prompt="cinematic shrine video",
        seed=12345,
        filename_prefix="serverfactory/ltx23/test",
        images=[
            {
                "image_bytes": b"fake-start-png",
                "image_filename": "start.png",
                "frame": 0,
                "strength": 1.0,
            },
            {
                "image_bytes": b"fake-end-webp",
                "image_filename": "end.webp",
                "frame": 88,
                "strength": 0.75,
            },
        ],
        return_files=False,
    )

    segment_images = builder_calls[0]["segment"]["images"]
    assert len(segment_images) == 2
    assert segment_images[0]["path"].startswith("serverfactory/ltx23/")
    assert segment_images[0]["path"].endswith(".png")
    assert segment_images[0]["frame"] == 0
    assert segment_images[0]["strength"] == 1.0
    assert segment_images[1]["path"].startswith("serverfactory/ltx23/")
    assert segment_images[1]["path"].endswith(".webp")
    assert segment_images[1]["frame"] == 88
    assert segment_images[1]["strength"] == 0.75
    assert not (tmp_path / "input" / segment_images[0]["path"]).exists()
    assert not (tmp_path / "input" / segment_images[1]["path"]).exists()
    assert result["parameters"]["images"] == segment_images


def test_ltx23_video_provider_reapplies_keyframes_after_latent_upsample(
    tmp_path: Path,
) -> None:
    base_workflow = tmp_path / "ltx23.json"
    base_workflow.write_text(json.dumps({"base": {"inputs": {}}}), encoding="utf-8")
    fake_client = FakeComfyClient()

    def fake_builder(*, raw_workflow, segment, enable_audio_input=False):
        images = segment["images"]
        return {
            "165": {
                "class_type": "LTXVImgToVideoInplaceKJ",
                "inputs": {
                    "vae": ["78", 0],
                    "latent": ["53", 0],
                    "num_images": "2",
                    "num_images.image_1": ["img1", 0],
                    "num_images.index_1": images[0]["frame"],
                    "num_images.strength_1": images[0]["strength"],
                    "num_images.image_2": ["img2", 0],
                    "num_images.index_2": images[1]["frame"],
                    "num_images.strength_2": images[1]["strength"],
                },
            },
            "166": {
                "class_type": "LTXVImgToVideoInplaceKJ",
                "inputs": {
                    "vae": ["78", 0],
                    "latent": ["47", 0],
                    "num_images": "1",
                    "num_images.image_1": ["img1", 0],
                    "num_images.index_1": 0,
                    "num_images.strength_1": 1,
                },
            },
            "161": {
                "class_type": "VHS_VideoCombine",
                "inputs": {"filename_prefix": segment["filename_prefix"]},
            },
        }

    provider = LTX23VideoProvider(
        LTX23VideoConfig(
            base_workflow=base_workflow,
            vendor_root=tmp_path / "vendor",
            server="http://comfy:8188",
            windows_bridge=False,
            scripts_root=tmp_path / "scripts",
            input_root=tmp_path / "input",
            timeout=7200.0,
            poll_interval=0.25,
            negative_prompt="default negative",
            width=960,
            height=544,
            fps=30.0,
            seconds=3,
            steps=8,
            filename_prefix="serverfactory/ltx23",
        ),
        client_factory=lambda cfg: fake_client,
        workflow_builder=fake_builder,
        frame_counter=lambda seconds, fps: 89,
    )

    provider.generate_video(
        positive_prompt="cinematic shrine video",
        seed=12345,
        filename_prefix="serverfactory/ltx23/test",
        images=[
            {
                "image_bytes": b"fake-start-png",
                "image_filename": "start.png",
                "frame": 0,
                "strength": 0.65,
            },
            {
                "image_bytes": b"fake-end-png",
                "image_filename": "end.png",
                "frame": 88,
                "strength": 0.75,
            },
        ],
        return_files=False,
    )

    upsample_inputs = fake_client.queued_prompts[0]["166"]["inputs"]
    assert upsample_inputs == {
        "vae": ["78", 0],
        "latent": ["47", 0],
        "num_images": "2",
        "num_images.image_1": ["img1", 0],
        "num_images.index_1": 0,
        "num_images.strength_1": 0.65,
        "num_images.image_2": ["img2", 0],
        "num_images.index_2": 88,
        "num_images.strength_2": 0.75,
    }


def test_ltx23_video_provider_load_checks_workflow_builder_and_backend_without_generation(
    tmp_path: Path,
) -> None:
    base_workflow = tmp_path / "ltx23.json"
    base_workflow.write_text(json.dumps({"base": {"inputs": {}}}), encoding="utf-8")
    vendor_root = tmp_path / "vendor"
    vendor_root.mkdir()
    fake_client = FakeComfyClient()
    builder_calls = []

    def fake_builder(*, raw_workflow, segment, enable_audio_input=False):
        builder_calls.append(
            {
                "raw_workflow": raw_workflow,
                "segment": segment,
                "enable_audio_input": enable_audio_input,
            }
        )
        return {"161": {"class_type": "VHS_VideoCombine", "inputs": {}}}

    provider = LTX23VideoProvider(
        LTX23VideoConfig(
            base_workflow=base_workflow,
            vendor_root=vendor_root,
            server="http://comfy:8188",
            seconds=3,
            fps=30.0,
            width=960,
            height=544,
            steps=8,
            filename_prefix="serverfactory/ltx23",
        ),
        client_factory=lambda cfg: fake_client,
        workflow_builder=fake_builder,
        frame_counter=lambda seconds, fps: 89,
    )

    result = provider.load()

    assert provider.metadata.loaded is True
    assert fake_client.ensure_ready_calls == 1
    assert fake_client.queued_prompts == []
    assert builder_calls == [
        {
            "raw_workflow": {"base": {"inputs": {}}},
            "segment": {
                "positive_prompt": "serverfactory preload check",
                "negative_prompt": provider._config.negative_prompt,
                "generate_frames": 89,
                "fps": 30.0,
                "width": 960,
                "height": 544,
                "seed": 1,
                "steps": 8,
                "filename_prefix": "serverfactory/ltx23",
                "images": [],
            },
            "enable_audio_input": False,
        }
    ]
    assert result == {
        "ok": True,
        "backend": "comfyui-ltx23",
        "action": "connect",
        "loaded_before": False,
        "loaded_after": True,
        "load_scope": "comfyui_backend",
        "backend_started": False,
        "server": "http://comfy:8188",
        "base_workflow": str(base_workflow),
        "note": "ComfyUI backend is ready; LTX2.3 weights load when a video generation workflow runs.",
    }


def test_ltx23_video_provider_uses_config_defaults_without_files(tmp_path: Path) -> None:
    base_workflow = tmp_path / "ltx23.json"
    base_workflow.write_text(json.dumps({"base": {"inputs": {}}}), encoding="utf-8")
    fake_client = FakeComfyClient()
    provider = LTX23VideoProvider(
        LTX23VideoConfig(
            base_workflow=base_workflow,
            vendor_root=tmp_path / "vendor",
            negative_prompt="default negative",
            width=640,
            height=360,
            fps=24.0,
            seconds=4,
            steps=6,
            filename_prefix="default/ltx23",
        ),
        client_factory=lambda cfg: fake_client,
        workflow_builder=lambda **kwargs: {"161": {"class_type": "Video", "inputs": {}}},
        frame_counter=lambda seconds, fps: 97,
    )

    result = provider.generate_video(positive_prompt="test prompt", seed=999, return_files=False)

    assert result["parameters"] == {
        "positive_prompt": "test prompt",
        "negative_prompt": "default negative",
        "frames": 97,
        "fps": 24.0,
        "width": 640,
        "height": 360,
        "seed": 999,
        "steps": 6,
        "filename_prefix": "default/ltx23",
    }
    assert fake_client.fetch_calls == []
    assert result["outputs"] == [
        {
            "node_id": "161",
            "kind": "gifs",
            "filename": "V001_00001.mp4",
            "subfolder": "serverfactory\\ltx23",
            "type": "output",
        }
    ]


def test_ltx23_video_provider_health_reports_paths(tmp_path: Path) -> None:
    base_workflow = tmp_path / "ltx23.json"
    base_workflow.write_text("{}", encoding="utf-8")
    vendor_root = tmp_path / "vendor"
    vendor_root.mkdir()
    scripts_root = tmp_path / "scripts"
    scripts_root.mkdir()
    (scripts_root / "windows_comfyui_request.ps1").write_text("", encoding="utf-8")
    (scripts_root / "windows_comfyui_fetch_file.ps1").write_text("", encoding="utf-8")
    provider = LTX23VideoProvider(
        LTX23VideoConfig(
            base_workflow=base_workflow,
            vendor_root=vendor_root,
            scripts_root=scripts_root,
            input_root=tmp_path / "input",
        )
    )

    assert provider.health() == {
        "ok": True,
        "base_workflow": str(base_workflow),
        "base_workflow_exists": True,
        "vendor_root": str(vendor_root),
        "vendor_root_exists": True,
        "server": "http://127.0.0.1:8188",
        "windows_bridge": True,
        "scripts_root": str(scripts_root),
        "scripts_root_exists": True,
        "request_script_exists": True,
        "fetch_script_exists": True,
        "input_root": str(tmp_path / "input"),
        "input_root_exists": False,
        "input_subdir": "serverfactory/ltx23",
        "loaded": False,
    }
