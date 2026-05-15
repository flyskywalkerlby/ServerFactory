from __future__ import annotations

import json
from pathlib import Path

from serverfactory.config import ZImageT2IConfig
from serverfactory.providers.zimage_t2i import ZImageT2IProvider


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
                            "filename": "zimage_00001_.png",
                            "subfolder": "",
                            "type": "output",
                        }
                    ]
                }
            },
        }

    def fetch(self, item):
        self.fetch_calls.append(item)
        return b"fake-zimage-png"


def write_base_workflow(path: Path) -> None:
    path.write_text(
        json.dumps(
            {
                "14": {"class_type": "CLIPTextEncode", "inputs": {"text": "old prompt"}},
                "15": {"class_type": "CLIPTextEncode", "inputs": {"text": "old neg"}},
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
                    },
                },
                "22": {
                    "class_type": "SaveImage",
                    "inputs": {"filename_prefix": "old/prefix"},
                },
            }
        ),
        encoding="utf-8",
    )


def test_zimage_t2i_provider_patches_workflow_and_returns_images(tmp_path: Path) -> None:
    base_workflow = tmp_path / "zimage.json"
    write_base_workflow(base_workflow)
    fake_client = FakeComfyClient()
    provider = ZImageT2IProvider(
        ZImageT2IConfig(
            base_workflow=base_workflow,
            server="http://comfy:8188",
            windows_bridge=False,
            scripts_root=tmp_path / "scripts",
            input_root=tmp_path / "input",
            timeout=7200.0,
            poll_interval=0.25,
            negative_prompt="default negative",
            width=1280,
            height=720,
            steps=8,
            cfg=1.0,
            denoise=1.0,
            batch_size=1,
            filename_prefix="serverfactory/zimage",
        ),
        client_factory=lambda cfg: fake_client,
    )

    result = provider.generate_image(
        prompt="quiet mountain shrine at dusk",
        negative_prompt="low quality",
        width=1024,
        height=576,
        seed=12345,
        steps=12,
        cfg=1.5,
        denoise=0.9,
        batch_size=2,
        filename_prefix="serverfactory/zimage/test",
        return_files=True,
        timeout=33.0,
    )

    assert provider.metadata.id == "zimage-t2i"
    assert provider.metadata.modality == "image-generation"
    assert provider.metadata.loaded is True
    assert fake_client.ensure_ready_calls == 1
    queued = fake_client.queued_prompts[0]
    assert queued["14"]["inputs"]["text"] == "quiet mountain shrine at dusk"
    assert queued["15"]["inputs"]["text"] == "low quality"
    assert queued["18"]["inputs"] == {"width": 1024, "height": 576, "batch_size": 2}
    assert queued["19"]["inputs"]["seed"] == 12345
    assert queued["19"]["inputs"]["steps"] == 12
    assert queued["19"]["inputs"]["cfg"] == 1.5
    assert queued["19"]["inputs"]["denoise"] == 0.9
    assert queued["22"]["inputs"]["filename_prefix"] == "serverfactory/zimage/test"
    assert fake_client.wait_calls == [
        {"prompt_id": "prompt-1", "timeout": 33.0, "poll_interval": 0.25}
    ]
    assert fake_client.fetch_calls == [
        {
            "node_id": "22",
            "output_kind": "images",
            "filename": "zimage_00001_.png",
            "subfolder": "",
            "type": "output",
        }
    ]
    assert result == {
        "prompt_id": "prompt-1",
        "status": {"status_str": "success"},
        "parameters": {
            "prompt": "quiet mountain shrine at dusk",
            "negative_prompt": "low quality",
            "width": 1024,
            "height": 576,
            "seed": 12345,
            "steps": 12,
            "cfg": 1.5,
            "denoise": 0.9,
            "batch_size": 2,
            "filename_prefix": "serverfactory/zimage/test",
        },
        "outputs": [
            {
                "node_id": "22",
                "kind": "images",
                "filename": "zimage_00001_.png",
                "subfolder": "",
                "type": "output",
                "size_bytes": 15,
                "content_base64": "ZmFrZS16aW1hZ2UtcG5n",
            }
        ],
    }


def test_zimage_t2i_provider_load_checks_workflow_and_backend_without_generation(
    tmp_path: Path,
) -> None:
    base_workflow = tmp_path / "zimage.json"
    write_base_workflow(base_workflow)
    fake_client = FakeComfyClient()
    provider = ZImageT2IProvider(
        ZImageT2IConfig(base_workflow=base_workflow, server="http://comfy:8188"),
        client_factory=lambda cfg: fake_client,
    )

    result = provider.load()

    assert provider.metadata.loaded is True
    assert fake_client.ensure_ready_calls == 1
    assert fake_client.queued_prompts == []
    assert result == {
        "ok": True,
        "backend": "comfyui-zimage",
        "action": "connect",
        "loaded_before": False,
        "loaded_after": True,
        "load_scope": "comfyui_backend",
        "backend_started": False,
        "server": "http://comfy:8188",
        "base_workflow": str(base_workflow),
        "note": "ComfyUI backend is ready; ZImage weights load when an image generation workflow runs.",
    }


def test_zimage_t2i_provider_uses_config_defaults_without_files(tmp_path: Path) -> None:
    base_workflow = tmp_path / "zimage.json"
    write_base_workflow(base_workflow)
    fake_client = FakeComfyClient()
    provider = ZImageT2IProvider(
        ZImageT2IConfig(
            base_workflow=base_workflow,
            input_root=tmp_path / "input",
            negative_prompt="default negative",
            width=640,
            height=360,
            steps=6,
            cfg=1.2,
            denoise=0.8,
            batch_size=1,
            filename_prefix="default/prefix",
        ),
        client_factory=lambda cfg: fake_client,
    )

    result = provider.generate_image(prompt="test prompt", seed=999, return_files=False)

    queued = fake_client.queued_prompts[0]
    assert queued["15"]["inputs"]["text"] == "default negative"
    assert queued["18"]["inputs"] == {"width": 640, "height": 360, "batch_size": 1}
    assert queued["19"]["inputs"]["steps"] == 6
    assert queued["19"]["inputs"]["cfg"] == 1.2
    assert queued["19"]["inputs"]["denoise"] == 0.8
    assert queued["22"]["inputs"]["filename_prefix"] == "default/prefix"
    assert fake_client.fetch_calls == []
    assert result["outputs"] == [
        {
            "node_id": "22",
            "kind": "images",
            "filename": "zimage_00001_.png",
            "subfolder": "",
            "type": "output",
        }
    ]


def test_zimage_t2i_provider_health_reports_paths(tmp_path: Path) -> None:
    base_workflow = tmp_path / "zimage.json"
    write_base_workflow(base_workflow)
    scripts_root = tmp_path / "scripts"
    scripts_root.mkdir()
    (scripts_root / "windows_comfyui_request.ps1").write_text("", encoding="utf-8")
    (scripts_root / "windows_comfyui_fetch_file.ps1").write_text("", encoding="utf-8")
    provider = ZImageT2IProvider(
        ZImageT2IConfig(
            base_workflow=base_workflow,
            scripts_root=scripts_root,
            input_root=tmp_path / "input",
        )
    )

    assert provider.health() == {
        "ok": True,
        "base_workflow": str(base_workflow),
        "base_workflow_exists": True,
        "server": "http://127.0.0.1:8188",
        "windows_bridge": True,
        "scripts_root": str(scripts_root),
        "scripts_root_exists": True,
        "request_script_exists": True,
        "fetch_script_exists": True,
        "input_root": str(tmp_path / "input"),
        "input_root_exists": False,
        "loaded": False,
    }
