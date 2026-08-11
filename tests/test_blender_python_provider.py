from __future__ import annotations

import base64
import json
import subprocess
from pathlib import Path

from serverfactory.config import BlenderPythonConfig
from serverfactory.providers.blender_python import BlenderPythonProvider


class FakeRunner:
    def __init__(self) -> None:
        self.calls = []

    def __call__(self, command, *, capture_output, timeout, env, cwd):
        self.calls.append(
            {
                "command": command,
                "capture_output": capture_output,
                "timeout": timeout,
                "env": env,
                "cwd": cwd,
            }
        )
        output_dir = Path(env["SERVERFACTORY_OUTPUT_DIR"])
        output_dir.mkdir(parents=True, exist_ok=True)
        (output_dir / "render.png").write_bytes(b"fake-render-png")
        (output_dir / "nested").mkdir()
        (output_dir / "nested" / "scene.blend").write_bytes(b"fake-blend")
        return subprocess.CompletedProcess(command, 0, stdout=b"rendered\n", stderr=b"")


def test_blender_python_provider_runs_uploaded_script_and_returns_outputs(
    tmp_path: Path,
) -> None:
    blender_exe = tmp_path / "blender.exe"
    blender_exe.write_bytes(b"fake-exe")
    runner = FakeRunner()
    provider = BlenderPythonProvider(
        BlenderPythonConfig(
            blender_exe=blender_exe,
            runs_root=tmp_path / "runs" / "blender",
            timeout=7200.0,
            max_return_file_bytes=1024,
        ),
        process_runner=runner,
        run_id_factory=lambda: "20260521_153012_ab12cd34",
    )

    result = provider.run_script(
        script_bytes=b"import bpy\n",
        script_filename="scene.py",
        assets=[
            {"filename": "texture.png", "content": b"fake-texture"},
            {"filename": "../unsafe.obj", "content": b"fake-obj"},
        ],
        params_json='{"camera":"front","resolution":[1920,1080]}',
        return_files=True,
        timeout=33.0,
    )

    run_dir = tmp_path / "runs" / "blender" / "20260521_153012_ab12cd34"
    assert provider.metadata.id == "blender-python"
    assert provider.metadata.modality == "blender"
    assert provider.metadata.loaded is False
    assert (run_dir / "script" / "scene.py").read_bytes() == b"import bpy\n"
    assert (run_dir / "inputs" / "texture.png").read_bytes() == b"fake-texture"
    assert (run_dir / "inputs" / "unsafe.obj").read_bytes() == b"fake-obj"
    assert json.loads((run_dir / "inputs" / "params.json").read_text(encoding="utf-8")) == {
        "camera": "front",
        "resolution": [1920, 1080],
    }
    assert (run_dir / "logs" / "stdout.txt").read_text(encoding="utf-8") == "rendered\n"
    assert json.loads((run_dir / "manifest.json").read_text(encoding="utf-8"))["status"] == "success"
    assert runner.calls == [
        {
            "command": [
                str(blender_exe),
                "--background",
                "--python",
                str(run_dir / "script" / "scene.py"),
                "--",
                "--input-dir",
                str(run_dir / "inputs"),
                "--output-dir",
                str(run_dir / "outputs"),
                "--params-file",
                str(run_dir / "inputs" / "params.json"),
            ],
            "capture_output": True,
            "timeout": 33.0,
            "env": runner.calls[0]["env"],
            "cwd": str(run_dir),
        }
    ]
    assert runner.calls[0]["env"]["SERVERFACTORY_RUN_DIR"] == str(run_dir)
    assert runner.calls[0]["env"]["SERVERFACTORY_INPUT_DIR"] == str(run_dir / "inputs")
    assert runner.calls[0]["env"]["SERVERFACTORY_OUTPUT_DIR"] == str(run_dir / "outputs")
    assert runner.calls[0]["env"]["SERVERFACTORY_PARAMS_JSON"] == '{"camera":"front","resolution":[1920,1080]}'
    assert result["run_id"] == "20260521_153012_ab12cd34"
    assert result["status"] == "success"
    assert result["exit_code"] == 0
    assert result["run_dir"] == str(run_dir)
    assert result["stdout_tail"] == "rendered\n"
    assert result["stderr_tail"] == ""
    outputs = {item["relative_path"]: item for item in result["outputs"]}
    assert outputs["render.png"]["content_base64"] == base64.b64encode(b"fake-render-png").decode(
        "ascii"
    )
    assert outputs["nested/scene.blend"]["content_base64"] == base64.b64encode(
        b"fake-blend"
    ).decode("ascii")


def test_blender_python_provider_omits_large_base64_payloads(tmp_path: Path) -> None:
    blender_exe = tmp_path / "blender.exe"
    blender_exe.write_bytes(b"fake-exe")

    def fake_runner(command, *, capture_output, timeout, env, cwd):
        output_dir = Path(env["SERVERFACTORY_OUTPUT_DIR"])
        output_dir.mkdir(parents=True, exist_ok=True)
        (output_dir / "large.bin").write_bytes(b"123456")
        return subprocess.CompletedProcess(command, 0, stdout=b"", stderr=b"")

    provider = BlenderPythonProvider(
        BlenderPythonConfig(
            blender_exe=blender_exe,
            runs_root=tmp_path / "runs",
            max_return_file_bytes=3,
        ),
        process_runner=fake_runner,
        run_id_factory=lambda: "run-large",
    )

    result = provider.run_script(
        script_bytes=b"print('x')",
        script_filename="scene.py",
        return_files=True,
    )

    assert result["outputs"] == [
        {
            "filename": "large.bin",
            "relative_path": "large.bin",
            "size_bytes": 6,
            "server_path": str(tmp_path / "runs" / "run-large" / "outputs" / "large.bin"),
            "content_base64_omitted": True,
            "content_base64_omitted_reason": "file exceeds max_return_file_bytes",
        }
    ]


def test_blender_python_provider_converts_wsl_paths_for_windows_blender(
    monkeypatch,
    tmp_path: Path,
) -> None:
    converted = []

    def fake_wslpath(command, *, capture_output, text, check):
        converted.append(command[-1])
        return subprocess.CompletedProcess(command, 0, stdout=f"WIN::{Path(command[-1]).name}\n")

    monkeypatch.setattr("serverfactory.providers.blender_python.subprocess.run", fake_wslpath)
    calls = []

    def fake_runner(command, *, capture_output, timeout, env, cwd):
        calls.append(
            {
                "command": command,
                "capture_output": capture_output,
                "timeout": timeout,
                "env": env,
                "cwd": cwd,
            }
        )
        return subprocess.CompletedProcess(command, 0, stdout=b"", stderr=b"")

    provider = BlenderPythonProvider(
        BlenderPythonConfig(
            blender_exe=Path("/mnt/d/Blender/Blender5.1/blender.exe"),
            runs_root=tmp_path / "runs",
        ),
        process_runner=fake_runner,
        run_id_factory=lambda: "run-win",
    )

    provider.run_script(script_bytes=b"print('x')", script_filename="scene.py")

    command = calls[0]["command"]
    env = calls[0]["env"]
    assert command[3] == "WIN::scene.py"
    assert command[6] == "WIN::inputs"
    assert command[8] == "WIN::outputs"
    assert command[10] == "WIN::params.json"
    assert env["SERVERFACTORY_INPUT_DIR"] == "WIN::inputs"
    assert env["SERVERFACTORY_OUTPUT_DIR"] == "WIN::outputs"
    assert "SERVERFACTORY_OUTPUT_DIR" in env["WSLENV"].split(":")
    assert "SERVERFACTORY_PARAMS_JSON" in env["WSLENV"].split(":")
    assert any(path.endswith("scene.py") for path in converted)


def test_blender_python_provider_marks_python_traceback_as_failed(tmp_path: Path) -> None:
    blender_exe = tmp_path / "blender.exe"
    blender_exe.write_bytes(b"fake-exe")

    def fake_runner(command, *, capture_output, timeout, env, cwd):
        return subprocess.CompletedProcess(
            command,
            0,
            stdout=b"Blender quit\n",
            stderr=b"Traceback (most recent call last):\nKeyError: 'SERVERFACTORY_OUTPUT_DIR'\n",
        )

    provider = BlenderPythonProvider(
        BlenderPythonConfig(blender_exe=blender_exe, runs_root=tmp_path / "runs"),
        process_runner=fake_runner,
        run_id_factory=lambda: "run-failed",
    )

    result = provider.run_script(script_bytes=b"print('x')", script_filename="scene.py")

    assert result["status"] == "failed"
    assert result["exit_code"] == 0
    assert "Traceback" in result["stderr_tail"]
