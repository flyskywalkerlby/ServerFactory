from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from threading import Lock
from typing import Any, Callable

from serverfactory.config import IndexTTS2Config
from serverfactory.providers.base import ModelMetadata, ProviderBase, release_python_memory


class IndexTTS2Provider(ProviderBase):
    def __init__(
        self,
        config: IndexTTS2Config,
        *,
        model_id: str = "indextts2",
        model_loader: Callable[[IndexTTS2Config], Any] | None = None,
        command_runner: Callable[..., subprocess.CompletedProcess[str]] | None = None,
    ) -> None:
        self._config = config
        self._model_id = model_id
        self._model_loader = model_loader
        self._command_runner = command_runner or subprocess.run
        self._model: Any | None = None
        self._lock = Lock()

    @property
    def metadata(self) -> ModelMetadata:
        return ModelMetadata(
            id=self._model_id,
            modality="tts",
            backend="indextts2",
            loaded=self._model is not None,
            description="Local IndexTTS2 single-utterance text-to-speech model",
            defaults={
                "response_format": "wav",
                "runtime": self._config.runtime,
                "emo_alpha": self._config.emo_alpha,
                "max_text_tokens_per_segment": self._config.max_text_tokens_per_segment,
            },
        )

    def health(self) -> dict[str, object]:
        config_path = self._config.path / "config.yaml"
        return {
            "ok": self._config.path.exists() and config_path.exists(),
            "path": str(self._config.path),
            "path_exists": self._config.path.exists(),
            "config_path": str(config_path),
            "config_exists": config_path.exists(),
            "vendor_root": str(self._config.vendor_root),
            "vendor_root_exists": self._config.vendor_root.exists(),
            "runtime": self._config.runtime,
            "conda_env": self._config.conda_env,
            "conda_executable": self._config.conda_executable,
            "loaded": self._model is not None,
        }

    def unload(self) -> dict[str, object]:
        with self._lock:
            loaded_before = self._model is not None
            self._model = None
            release_python_memory()
            return {
                "ok": True,
                "backend": "indextts2",
                "action": "unload" if loaded_before else "noop",
                "loaded_before": loaded_before,
                "loaded_after": self._model is not None,
            }

    def synthesize(
        self,
        text: str,
        *,
        prompt_wav: str | None = None,
        response_format: str = "wav",
        emo_vector: list[float] | None = None,
        emo_alpha: float | None = None,
        use_emo_text: bool | None = None,
        emo_text: str | None = None,
        max_text_tokens_per_segment: int | None = None,
        **_: object,
    ) -> tuple[bytes, str]:
        if response_format != "wav":
            raise ValueError("IndexTTS2Provider only supports response_format='wav'.")
        if not prompt_wav:
            raise ValueError("IndexTTS2Provider requires prompt_wav.")

        with self._lock:
            temp_path = _temp_wav_path()
            try:
                payload = self._build_payload(
                    text=text,
                    prompt_wav=prompt_wav,
                    output_path=temp_path,
                    emo_vector=emo_vector,
                    emo_alpha=emo_alpha,
                    use_emo_text=use_emo_text,
                    emo_text=emo_text,
                    max_text_tokens_per_segment=max_text_tokens_per_segment,
                )
                if self._config.runtime == "in_process" or self._model_loader is not None:
                    self._infer_in_process(payload)
                elif self._config.runtime == "subprocess":
                    self._infer_subprocess(payload)
                else:
                    raise ValueError(f"Unsupported IndexTTS2 runtime: {self._config.runtime}")
                return temp_path.read_bytes(), "audio/wav"
            finally:
                temp_path.unlink(missing_ok=True)

    def _build_payload(
        self,
        *,
        text: str,
        prompt_wav: str,
        output_path: Path,
        emo_vector: list[float] | None,
        emo_alpha: float | None,
        use_emo_text: bool | None,
        emo_text: str | None,
        max_text_tokens_per_segment: int | None,
    ) -> dict[str, object]:
        return {
            "model_dir": str(self._config.path),
            "config_path": str(self._config.path / "config.yaml"),
            "vendor_root": str(self._config.vendor_root),
            "device": self._config.device,
            "use_fp16": self._config.use_fp16,
            "use_cuda_kernel": self._config.use_cuda_kernel,
            "prompt_wav": prompt_wav,
            "text": text,
            "output_path": str(output_path),
            "emo_vector": emo_vector,
            "emo_alpha": self._config.emo_alpha if emo_alpha is None else emo_alpha,
            "use_emo_text": bool(use_emo_text),
            "emo_text": emo_text,
            "max_text_tokens_per_segment": (
                self._config.max_text_tokens_per_segment
                if max_text_tokens_per_segment is None
                else max_text_tokens_per_segment
            ),
        }

    def _infer_in_process(self, payload: dict[str, object]) -> None:
        model = self._load_model()
        model.infer(
            spk_audio_prompt=payload["prompt_wav"],
            text=payload["text"],
            output_path=payload["output_path"],
            emo_vector=payload["emo_vector"],
            emo_alpha=payload["emo_alpha"],
            use_emo_text=payload["use_emo_text"],
            emo_text=payload["emo_text"],
            verbose=False,
            max_text_tokens_per_segment=payload["max_text_tokens_per_segment"],
        )

    def _infer_subprocess(self, payload: dict[str, object]) -> None:
        command = [
            self._config.conda_executable,
            "run",
            "--no-capture-output",
            "-n",
            self._config.conda_env,
            "python",
            "-m",
            "serverfactory.providers.indextts2_runner",
        ]
        completed = self._command_runner(
            command,
            input=json.dumps(payload, ensure_ascii=False),
            text=True,
            capture_output=True,
            timeout=self._config.runner_timeout_seconds,
            check=False,
            env=self._runner_env(),
            cwd=str(_repo_root()),
        )
        if completed.returncode != 0:
            output = (completed.stderr or completed.stdout or "").strip()
            if len(output) > 4000:
                output = output[-4000:]
            raise RuntimeError(
                f"IndexTTS2 subprocess failed with exit code {completed.returncode}: {output}"
            )

    def _runner_env(self) -> dict[str, str]:
        env = os.environ.copy()
        env["PYTHONPATH"] = _prepend_pythonpath(
            [str(_repo_root()), str(self._config.vendor_root)],
            env.get("PYTHONPATH"),
        )
        env["PYTHONUNBUFFERED"] = "1"
        env.setdefault("MPLCONFIGDIR", "/tmp/mpl")
        env.setdefault("NUMBA_CACHE_DIR", "/tmp/numba-cache")
        env.setdefault("HF_HUB_OFFLINE", "1")
        env.setdefault("TRANSFORMERS_OFFLINE", "1")
        return env

    def _load_model(self) -> Any:
        if self._model is None:
            if self._model_loader is not None:
                self._model = self._model_loader(self._config)
            else:
                self._ensure_vendor_path()
                from indextts.infer_v2 import IndexTTS2

                self._model = IndexTTS2(
                    cfg_path=str(self._config.path / "config.yaml"),
                    model_dir=str(self._config.path),
                    use_fp16=self._config.use_fp16,
                    device=self._config.device,
                    use_cuda_kernel=self._config.use_cuda_kernel,
                )
        return self._model

    def _ensure_vendor_path(self) -> None:
        vendor = str(self._config.vendor_root)
        if vendor not in sys.path:
            sys.path.insert(0, vendor)


def _temp_wav_path() -> Path:
    handle = tempfile.NamedTemporaryFile(prefix="serverfactory-indextts2-", suffix=".wav", delete=False)
    handle.close()
    return Path(handle.name)


def _repo_root() -> Path:
    return Path(__file__).resolve().parents[2]


def _prepend_pythonpath(paths: list[str], existing: str | None) -> str:
    parts = [path for path in paths if path]
    if existing:
        parts.append(existing)
    return os.pathsep.join(parts)
