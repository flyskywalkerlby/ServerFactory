from __future__ import annotations

import json
from pathlib import Path

from serverfactory.config import Flux2KleinConfig
from serverfactory.providers.flux2_klein import Flux2KleinProvider


class FakeComfyClient:
    def __init__(self) -> None:
        self.queued_prompts = []
        self.wait_calls = []
        self.fetch_calls = []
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
                "28": {
                    "images": [
                        {
                            "filename": "flux2_klein_00001_.png",
                            "subfolder": "",
                            "type": "output",
                        }
                    ]
                }
            },
        }

    def fetch(self, item):
        self.fetch_calls.append(item)
        return b"fake-flux2-klein-png"


def write_base_workflow(path: Path) -> None:
    path.write_text(
        json.dumps(
            {
                "10": {
                    "class_type": "UNETLoader",
                    "inputs": {"unet_name": "flux-2-klein-4b.safetensors"},
                },
                "11": {
                    "class_type": "Flux2KleinShardedTextEncoderLoader",
                    "inputs": {"model_dir": "D:\\Novel2Anime\\models\\image\\FLUX.2-klein-4B\\text_encoder"},
                },
                "12": {"class_type": "VAELoader", "inputs": {"vae_name": "flux2-vae.safetensors"}},
                "13": {
                    "class_type": "LoadImage",
                    "inputs": {"image": "old.png", "upload": "image"},
                },
                "14": {
                    "class_type": "ImageScaleToTotalPixels",
                    "inputs": {"image": ["13", 0], "megapixels": 1.0},
                },
                "16": {"class_type": "CLIPTextEncode", "inputs": {"text": "old prompt"}},
                "17": {"class_type": "CLIPTextEncode", "inputs": {"text": "old negative"}},
                "21": {"class_type": "CFGGuider", "inputs": {"cfg": 1.0}},
                "23": {
                    "class_type": "Flux2Scheduler",
                    "inputs": {"steps": 4, "width": ["15", 0], "height": ["15", 1]},
                },
                "24": {
                    "class_type": "EmptyFlux2LatentImage",
                    "inputs": {"width": ["15", 0], "height": ["15", 1], "batch_size": 1},
                },
                "25": {"class_type": "RandomNoise", "inputs": {"noise_seed": 1}},
                "28": {"class_type": "SaveImage", "inputs": {"filename_prefix": "old/prefix"}},
            }
        ),
        encoding="utf-8",
    )


def test_flux2_klein_provider_stages_uploaded_image_and_patches_workflow(
    tmp_path: Path,
) -> None:
    base_workflow = tmp_path / "flux2-klein.json"
    write_base_workflow(base_workflow)
    fake_client = FakeComfyClient()
    provider = Flux2KleinProvider(
        Flux2KleinConfig(
            base_workflow=base_workflow,
            server="http://comfy:8188",
            windows_bridge=False,
            scripts_root=tmp_path / "scripts",
            input_root=tmp_path / "input",
            input_subdir="serverfactory/flux2-klein",
            timeout=7200.0,
            poll_interval=0.25,
            negative_prompt="default negative",
            steps=6,
            cfg=1.0,
            megapixels=1.25,
            batch_size=1,
            filename_prefix="serverfactory/flux2-klein",
        ),
        client_factory=lambda cfg: fake_client,
    )

    result = provider.edit_image(
        image_bytes=b"fake-source-png",
        image_filename="source.png",
        prompt="make the background rainy at night",
        negative_prompt="low quality",
        seed=12345,
        steps=8,
        cfg=1.2,
        megapixels=1.5,
        batch_size=2,
        filename_prefix="serverfactory/flux2-klein/test",
        return_files=True,
        timeout=33.0,
    )

    assert provider.metadata.id == "flux2-klein"
    assert provider.metadata.modality == "image-edit"
    assert provider.metadata.loaded is True
    assert fake_client.ensure_ready_calls == 1
    staged_input = result["parameters"]["staged_input"]
    assert staged_input.startswith("serverfactory/flux2-klein/")
    staged_path = tmp_path / "input" / staged_input
    assert not staged_path.exists()
    queued = fake_client.queued_prompts[0]
    assert queued["13"]["inputs"] == {"image": staged_input, "upload": "image"}
    assert queued["14"]["inputs"]["megapixels"] == 1.5
    assert queued["16"]["inputs"]["text"] == "make the background rainy at night"
    assert queued["17"]["inputs"]["text"] == "low quality"
    assert queued["21"]["inputs"]["cfg"] == 1.2
    assert queued["23"]["inputs"]["steps"] == 8
    assert queued["24"]["inputs"]["batch_size"] == 2
    assert queued["25"]["inputs"]["noise_seed"] == 12345
    assert queued["28"]["inputs"]["filename_prefix"] == "serverfactory/flux2-klein/test"
    assert fake_client.wait_calls == [
        {"prompt_id": "prompt-1", "timeout": 33.0, "poll_interval": 0.25}
    ]
    assert fake_client.fetch_calls == [
        {
            "node_id": "28",
            "output_kind": "images",
            "filename": "flux2_klein_00001_.png",
            "subfolder": "",
            "type": "output",
        }
    ]
    assert result["outputs"][0]["content_base64"] == "ZmFrZS1mbHV4Mi1rbGVpbi1wbmc="


def test_flux2_klein_provider_load_checks_workflow_and_backend_without_generation(
    tmp_path: Path,
) -> None:
    base_workflow = tmp_path / "flux2-klein.json"
    write_base_workflow(base_workflow)
    fake_client = FakeComfyClient()
    provider = Flux2KleinProvider(
        Flux2KleinConfig(base_workflow=base_workflow, server="http://comfy:8188"),
        client_factory=lambda cfg: fake_client,
    )

    result = provider.load()

    assert provider.metadata.loaded is True
    assert fake_client.ensure_ready_calls == 1
    assert fake_client.queued_prompts == []
    assert result == {
        "ok": True,
        "backend": "comfyui-flux2-klein",
        "action": "connect",
        "loaded_before": False,
        "loaded_after": True,
        "load_scope": "comfyui_backend",
        "backend_started": False,
        "server": "http://comfy:8188",
        "base_workflow": str(base_workflow),
        "note": "ComfyUI backend is ready; Flux2 Klein weights load when an image edit workflow runs.",
    }
