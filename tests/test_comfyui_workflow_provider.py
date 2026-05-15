from __future__ import annotations

import json
import subprocess
from pathlib import Path

from serverfactory.config import ComfyUIWorkflowConfig
from serverfactory.providers import comfyui_workflow
from serverfactory.providers.comfyui_workflow import ComfyUIClient, ComfyUIWorkflowProvider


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
                            "filename": "ComfyUI_00001_.png",
                            "subfolder": "",
                            "type": "output",
                        }
                    ]
                }
            },
        }

    def fetch(self, item):
        self.fetch_calls.append(item)
        return b"fake-image-bytes"


def test_comfyui_workflow_provider_stages_inputs_and_returns_outputs(tmp_path: Path) -> None:
    source_image = tmp_path / "source.png"
    source_image.write_bytes(b"source-image")
    input_root = tmp_path / "comfy-input"
    fake_client = FakeComfyClient()
    provider = ComfyUIWorkflowProvider(
        ComfyUIWorkflowConfig(
            server="http://comfy:8188",
            windows_bridge=False,
            scripts_root=tmp_path / "scripts",
            input_root=input_root,
            timeout=7200.0,
            poll_interval=1.0,
        ),
        client_factory=lambda cfg: fake_client,
    )
    workflow = {
        "prompt": {
            "12": {
                "class_type": "LoadImage",
                "inputs": {"image": str(source_image), "upload": "image"},
            },
            "22": {"class_type": "SaveImage", "inputs": {"filename_prefix": "demo"}},
        }
    }

    result = provider.run_workflow(
        json.dumps(workflow).encode("utf-8"),
        workflow_filename="workflow.json",
        return_files=True,
        timeout=33.0,
    )

    assert provider.metadata.id == "comfyui-workflow"
    assert provider.metadata.modality == "workflow"
    assert provider.metadata.loaded is True
    assert fake_client.ensure_ready_calls == 1
    assert result["prompt_id"] == "prompt-1"
    assert result["status"] == {"status_str": "success"}
    assert result["staged_inputs"] == [
        {
            "node_id": "12",
            "field": "image",
            "source": str(source_image.resolve()),
            "staged": "source.png",
        }
    ]
    assert (input_root / "source.png").read_bytes() == b"source-image"
    queued = fake_client.queued_prompts[0]
    assert queued["12"]["inputs"]["image"] == "source.png"
    assert fake_client.wait_calls == [
        {"prompt_id": "prompt-1", "timeout": 33.0, "poll_interval": 1.0}
    ]
    assert fake_client.fetch_calls == [
        {
            "node_id": "22",
            "output_kind": "images",
            "filename": "ComfyUI_00001_.png",
            "subfolder": "",
            "type": "output",
        }
    ]
    assert result["outputs"] == [
        {
            "node_id": "22",
            "kind": "images",
            "filename": "ComfyUI_00001_.png",
            "subfolder": "",
            "type": "output",
            "size_bytes": 16,
            "content_base64": "ZmFrZS1pbWFnZS1ieXRlcw==",
        }
    ]


def test_comfyui_workflow_provider_load_checks_backend_without_queueing_prompt(
    tmp_path: Path,
) -> None:
    fake_client = FakeComfyClient()
    provider = ComfyUIWorkflowProvider(
        ComfyUIWorkflowConfig(
            server="http://comfy:8188",
            windows_bridge=False,
            input_root=tmp_path / "input",
        ),
        client_factory=lambda cfg: fake_client,
    )

    result = provider.load()

    assert provider.metadata.loaded is True
    assert fake_client.ensure_ready_calls == 1
    assert fake_client.queued_prompts == []
    assert result == {
        "ok": True,
        "backend": "comfyui",
        "action": "connect",
        "loaded_before": False,
        "loaded_after": True,
        "load_scope": "comfyui_backend",
        "backend_started": False,
        "server": "http://comfy:8188",
        "note": "ComfyUI backend is ready; model weights are loaded by ComfyUI when a workflow runs.",
    }


def test_comfyui_workflow_provider_can_return_metadata_without_files(tmp_path: Path) -> None:
    fake_client = FakeComfyClient()
    provider = ComfyUIWorkflowProvider(
        ComfyUIWorkflowConfig(input_root=tmp_path / "input"),
        client_factory=lambda cfg: fake_client,
    )
    workflow = {"1": {"class_type": "SaveImage", "inputs": {"filename_prefix": "demo"}}}

    result = provider.run_workflow(json.dumps(workflow).encode("utf-8"), return_files=False)

    assert fake_client.fetch_calls == []
    assert result["outputs"] == [
        {
            "node_id": "22",
            "kind": "images",
            "filename": "ComfyUI_00001_.png",
            "subfolder": "",
            "type": "output",
        }
    ]


def test_comfyui_workflow_provider_health_reports_bridge_paths(tmp_path: Path) -> None:
    scripts_root = tmp_path / "scripts"
    scripts_root.mkdir()
    (scripts_root / "windows_comfyui_request.ps1").write_text("", encoding="utf-8")
    (scripts_root / "windows_comfyui_fetch_file.ps1").write_text("", encoding="utf-8")
    provider = ComfyUIWorkflowProvider(
        ComfyUIWorkflowConfig(scripts_root=scripts_root, input_root=tmp_path / "input")
    )

    assert provider.health() == {
        "ok": True,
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


def test_comfyui_client_windows_bridge_passes_configured_port(monkeypatch, tmp_path: Path) -> None:
    scripts_root = tmp_path / "scripts"
    scripts_root.mkdir()
    (scripts_root / "windows_comfyui_request.ps1").write_text("", encoding="utf-8")
    captured = {}

    def fake_run(command, *, capture_output: bool, timeout: float, check: bool = False, env=None):
        captured["command"] = command
        captured["capture_output"] = capture_output
        captured["timeout"] = timeout
        captured["check"] = check
        captured["env"] = env
        return subprocess.CompletedProcess(command, 0, b'{"prompt_id": "prompt-1"}', b"")

    monkeypatch.setattr(subprocess, "run", fake_run)
    monkeypatch.setattr(comfyui_workflow, "_wsl_to_windows", lambda path: str(path))
    client = ComfyUIClient(
        ComfyUIWorkflowConfig(
            server="http://127.0.0.1:9191",
            windows_bridge=True,
            scripts_root=scripts_root,
            input_root=tmp_path / "input",
        )
    )

    assert client.queue_prompt({}) == "prompt-1"
    assert captured["env"]["COMFYUI_PORT"] == "9191"


def test_comfyui_client_windows_bridge_stderr_is_a_request_failure(
    monkeypatch,
    tmp_path: Path,
) -> None:
    scripts_root = tmp_path / "scripts"
    scripts_root.mkdir()
    (scripts_root / "windows_comfyui_request.ps1").write_text("", encoding="utf-8")

    def fake_run(command, *, capture_output: bool, timeout: float, check: bool = False, env=None):
        return subprocess.CompletedProcess(
            command,
            0,
            b"",
            "Invoke-WebRequest : cannot connect".encode("utf-8"),
        )

    monkeypatch.setattr(subprocess, "run", fake_run)
    client = ComfyUIClient(
        ComfyUIWorkflowConfig(
            server="http://127.0.0.1:9191",
            windows_bridge=True,
            scripts_root=scripts_root,
            input_root=tmp_path / "input",
        )
    )

    try:
        client.check_ready()
    except RuntimeError as exc:
        assert "Invoke-WebRequest" in str(exc)
    else:
        raise AssertionError("PowerShell stderr must fail the ComfyUI readiness check.")


def test_comfyui_client_ensure_ready_starts_windows_backend_when_offline(
    monkeypatch,
    tmp_path: Path,
) -> None:
    scripts_root = tmp_path / "scripts"
    scripts_root.mkdir()
    start_script = scripts_root / "start_windows_comfyui.ps1"
    start_script.write_text("", encoding="utf-8")
    client = ComfyUIClient(
        ComfyUIWorkflowConfig(
            server="http://127.0.0.1:9191",
            windows_bridge=True,
            scripts_root=scripts_root,
            input_root=tmp_path / "input",
        )
    )
    check_calls = 0
    captured = {}

    def fake_check_ready():
        nonlocal check_calls
        check_calls += 1
        if check_calls == 1:
            raise RuntimeError("offline")
        return {"system_stats": {"devices": []}}

    def fake_run(command, *, capture_output: bool, timeout: float, env=None):
        captured["command"] = command
        captured["capture_output"] = capture_output
        captured["timeout"] = timeout
        captured["env"] = env
        return subprocess.CompletedProcess(command, 0, b"4321\n", b"")

    monkeypatch.setattr(client, "check_ready", fake_check_ready)
    monkeypatch.setattr(subprocess, "run", fake_run)

    result = client.ensure_ready(startup_timeout=1.0, poll_interval=0.0)

    assert check_calls == 2
    assert captured["command"] == [
        "powershell.exe",
        "-ExecutionPolicy",
        "Bypass",
        "-File",
        str(start_script),
    ]
    assert captured["env"]["COMFYUI_PORT"] == "9191"
    assert result == {
        "ok": True,
        "backend": "comfyui",
        "action": "start_backend",
        "backend_started": True,
        "server": "http://127.0.0.1:9191",
        "start_pid": "4321",
    }
