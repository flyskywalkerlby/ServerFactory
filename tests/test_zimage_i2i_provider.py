from __future__ import annotations

import json
from pathlib import Path

from serverfactory.config import ZImageI2IConfig
from serverfactory.providers.zimage_i2i import ZImageI2IProvider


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
                "22": {
                    "images": [
                        {
                            "filename": "zimage_i2i_00001_.png",
                            "subfolder": "",
                            "type": "output",
                        }
                    ]
                }
            },
        }

    def fetch(self, item):
        self.fetch_calls.append(item)
        return b"fake-zimage-i2i-png"


def write_base_workflow(path: Path) -> None:
    path.write_text(
        json.dumps(
            {
                "10": {
                    "class_type": "ZImageShardedUNETLoader",
                    "inputs": {"model_dir": "D:\\Models\\ZImage\\transformer"},
                },
                "11": {
                    "class_type": "ZImageShardedTextEncoderLoader",
                    "inputs": {"model_dir": "D:\\Models\\ZImage\\text_encoder"},
                },
                "12": {"class_type": "VAELoader", "inputs": {"vae_name": "ae.safetensors"}},
                "14": {"class_type": "CLIPTextEncode", "inputs": {"text": "old prompt"}},
                "15": {"class_type": "CLIPTextEncode", "inputs": {"text": "old neg"}},
                "16": {"class_type": "ConditioningZeroOut", "inputs": {"conditioning": ["15", 0]}},
                "17": {"class_type": "ModelSamplingAuraFlow", "inputs": {"model": ["10", 0]}},
                "18": {
                    "class_type": "EmptySD3LatentImage",
                    "inputs": {"width": 1, "height": 1, "batch_size": 1},
                },
                "19": {
                    "class_type": "KSampler",
                    "inputs": {
                        "seed": 1,
                        "steps": 1,
                        "cfg": 1.0,
                        "denoise": 1.0,
                        "latent_image": ["18", 0],
                    },
                },
                "20": {"class_type": "VAEDecode", "inputs": {"samples": ["19", 0]}},
                "22": {
                    "class_type": "SaveImage",
                    "inputs": {"filename_prefix": "old/prefix"},
                },
            }
        ),
        encoding="utf-8",
    )


def test_zimage_i2i_provider_stages_uploaded_image_and_patches_workflow(
    tmp_path: Path,
) -> None:
    base_workflow = tmp_path / "zimage.json"
    write_base_workflow(base_workflow)
    fake_client = FakeComfyClient()
    provider = ZImageI2IProvider(
        ZImageI2IConfig(
            base_workflow=base_workflow,
            server="http://comfy:8188",
            windows_bridge=False,
            scripts_root=tmp_path / "scripts",
            input_root=tmp_path / "input",
            input_subdir="serverfactory/zimage-i2i",
            timeout=7200.0,
            poll_interval=0.25,
            negative_prompt="default negative",
            steps=8,
            cfg=1.0,
            denoise=0.45,
            filename_prefix="serverfactory/zimage-i2i",
        ),
        client_factory=lambda cfg: fake_client,
    )

    result = provider.edit_image(
        image_bytes=b"fake-source-png",
        image_filename="source.png",
        prompt="keep composition, make it rainy at night",
        negative_prompt="low quality",
        seed=12345,
        steps=12,
        cfg=1.5,
        denoise=0.55,
        filename_prefix="serverfactory/zimage-i2i/test",
        return_files=True,
        timeout=33.0,
    )

    assert provider.metadata.id == "zimage-i2i"
    assert provider.metadata.modality == "image-edit"
    assert provider.metadata.loaded is True
    assert fake_client.ensure_ready_calls == 1
    staged_input = result["parameters"]["staged_input"]
    assert staged_input.startswith("serverfactory/zimage-i2i/")
    staged_path = tmp_path / "input" / staged_input
    assert not staged_path.exists()
    queued = fake_client.queued_prompts[0]
    assert queued["14"]["inputs"]["text"] == "keep composition, make it rainy at night"
    assert queued["15"]["inputs"]["text"] == "low quality"
    assert queued["18"]["class_type"] == "LoadImage"
    assert queued["18"]["inputs"] == {"image": staged_input, "upload": "image"}
    assert queued["23"]["class_type"] == "VAEEncode"
    assert queued["23"]["inputs"] == {"pixels": ["18", 0], "vae": ["12", 0]}
    assert queued["19"]["inputs"]["latent_image"] == ["23", 0]
    assert queued["19"]["inputs"]["seed"] == 12345
    assert queued["19"]["inputs"]["steps"] == 12
    assert queued["19"]["inputs"]["cfg"] == 1.5
    assert queued["19"]["inputs"]["denoise"] == 0.55
    assert queued["22"]["inputs"]["filename_prefix"] == "serverfactory/zimage-i2i/test"
    assert fake_client.wait_calls == [
        {"prompt_id": "prompt-1", "timeout": 33.0, "poll_interval": 0.25}
    ]
    assert fake_client.fetch_calls == [
        {
            "node_id": "22",
            "output_kind": "images",
            "filename": "zimage_i2i_00001_.png",
            "subfolder": "",
            "type": "output",
        }
    ]
    assert result["outputs"][0]["content_base64"] == "ZmFrZS16aW1hZ2UtaTJpLXBuZw=="


def test_zimage_i2i_provider_load_checks_workflow_and_backend_without_generation(
    tmp_path: Path,
) -> None:
    base_workflow = tmp_path / "zimage.json"
    write_base_workflow(base_workflow)
    fake_client = FakeComfyClient()
    provider = ZImageI2IProvider(
        ZImageI2IConfig(base_workflow=base_workflow, server="http://comfy:8188"),
        client_factory=lambda cfg: fake_client,
    )

    result = provider.load()

    assert provider.metadata.loaded is True
    assert fake_client.ensure_ready_calls == 1
    assert fake_client.queued_prompts == []
    assert result == {
        "ok": True,
        "backend": "comfyui-zimage-i2i",
        "action": "connect",
        "loaded_before": False,
        "loaded_after": True,
        "load_scope": "comfyui_backend",
        "backend_started": False,
        "server": "http://comfy:8188",
        "base_workflow": str(base_workflow),
        "note": "ComfyUI backend is ready; ZImage i2i weights load when an image edit workflow runs.",
    }
