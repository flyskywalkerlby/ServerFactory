from __future__ import annotations

import json
import os
import queue
import signal
import subprocess
import sys
import tempfile
import time
import uuid
from pathlib import Path
from threading import Lock, Thread
from typing import Any, Callable

from serverfactory.config import IndexTTS2Config
from serverfactory.providers.base import ModelMetadata, ProviderBase, release_python_memory


EMOTION_TO_VECTOR: dict[str, list[float]] = {
    "happy": [0.9, 0.0, 0.0, 0.0, 0.0, 0.0, 0.2, 0.2],
    "angry": [0.0, 0.9, 0.0, 0.1, 0.2, 0.0, 0.0, 0.0],
    "sad": [0.0, 0.0, 0.9, 0.1, 0.0, 0.3, 0.0, 0.2],
    "fear": [0.0, 0.1, 0.2, 0.9, 0.0, 0.1, 0.1, 0.0],
    "disgust": [0.0, 0.5, 0.0, 0.1, 0.9, 0.0, 0.0, 0.0],
    "melancholy": [0.0, 0.0, 0.4, 0.0, 0.0, 0.9, 0.0, 0.3],
    "surprise": [0.2, 0.1, 0.0, 0.2, 0.0, 0.0, 0.9, 0.0],
    "calm": [0.0, 0.0, 0.1, 0.0, 0.0, 0.1, 0.0, 0.9],
}

EMOTION_ALIASES = {
    "afraid": "fear",
    "disgusted": "disgust",
    "melancholic": "melancholy",
    "surprised": "surprise",
    "开心": "happy",
    "愤怒": "angry",
    "悲伤": "sad",
    "恐惧": "fear",
    "厌恶": "disgust",
    "忧郁": "melancholy",
    "惊讶": "surprise",
    "平静": "calm",
}

DELIVERY_TO_CN = {
    "normal": "平稳",
    "whisper": "压低声音",
    "shout": "大声喊出",
    "scream": "惊叫尖叫",
    "trembling": "发抖地说",
    "crying": "带哭腔地说",
    "urgent": "急促地说",
    "exhausted": "疲惫虚弱地说",
}

EMOTION_TO_CN = {
    "happy": "开心",
    "angry": "愤怒",
    "sad": "悲伤",
    "fear": "恐惧",
    "disgust": "厌恶",
    "melancholy": "忧郁",
    "surprise": "惊讶",
    "calm": "平静",
}

INTENSITY_TO_ALPHA = {"low": 0.35, "medium": 0.55, "high": 0.75}


class IndexTTS2Provider(ProviderBase):
    def __init__(
        self,
        config: IndexTTS2Config,
        *,
        model_id: str = "indextts2",
        model_loader: Callable[[IndexTTS2Config], Any] | None = None,
        worker_factory: Callable[[IndexTTS2Config], Any] | None = None,
        command_runner: Callable[..., subprocess.CompletedProcess[str]] | None = None,
    ) -> None:
        self._config = config
        self._model_id = model_id
        self._model_loader = model_loader
        self._worker_factory = worker_factory
        self._command_runner = command_runner or subprocess.run
        self._model: Any | None = None
        self._worker: Any | None = None
        self._lock = Lock()

    @property
    def metadata(self) -> ModelMetadata:
        return ModelMetadata(
            id=self._model_id,
            modality="tts",
            backend="indextts2",
            loaded=self._loaded,
            description="Local IndexTTS2 single-utterance text-to-speech model",
            defaults={
                "response_format": "wav",
                "runtime": self._config.runtime,
                "emo_alpha": self._config.emo_alpha,
                "max_text_tokens_per_segment": self._config.max_text_tokens_per_segment,
                "emotion_presets": sorted(EMOTION_TO_VECTOR),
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
            "worker_pid": self._worker_pid,
            "loaded": self._loaded,
        }

    def load(self) -> dict[str, object]:
        with self._lock:
            loaded_before = self._loaded
            if self._config.runtime == "worker":
                self._load_worker()
            elif self._config.runtime == "in_process" or self._model_loader is not None:
                self._load_model()
            elif self._config.runtime == "subprocess":
                return {
                    "ok": True,
                    "backend": "indextts2",
                    "action": "noop",
                    "loaded_before": loaded_before,
                    "loaded_after": self._loaded,
                    "runtime": self._config.runtime,
                    "load_scope": "none",
                    "note": "subprocess runtime has no persistent model to preload.",
                }
            else:
                raise ValueError(f"Unsupported IndexTTS2 runtime: {self._config.runtime}")
            result = {
                "ok": True,
                "backend": "indextts2",
                "action": "load",
                "loaded_before": loaded_before,
                "loaded_after": self._loaded,
                "runtime": self._config.runtime,
                "load_scope": (
                    "worker" if self._config.runtime == "worker" else "model"
                ),
            }
            if self._worker_pid is not None:
                result["worker_pid"] = self._worker_pid
            return result

    def unload(self) -> dict[str, object]:
        with self._lock:
            loaded_before = self._loaded
            worker = self._worker
            self._worker = None
            self._model = None
            if worker is not None:
                worker.close()
            release_python_memory()
            return {
                "ok": True,
                "backend": "indextts2",
                "action": "unload" if loaded_before else "noop",
                "loaded_before": loaded_before,
                "loaded_after": self._loaded,
            }

    def synthesize(
        self,
        text: str,
        *,
        prompt_wav: str | None = None,
        response_format: str = "wav",
        emo_audio_prompt: str | None = None,
        emo_vector: list[float] | None = None,
        emo_alpha: float | None = None,
        use_emo_text: bool | None = None,
        emo_text: str | None = None,
        emotion: str | None = None,
        delivery: str | None = None,
        intensity: str | None = None,
        use_random: bool | None = None,
        interval_silence: int | None = None,
        max_text_tokens_per_segment: int | None = None,
        **generation_kwargs: object,
    ) -> tuple[bytes, str]:
        if response_format != "wav":
            raise ValueError("IndexTTS2Provider only supports response_format='wav'.")
        if not prompt_wav:
            raise ValueError("IndexTTS2Provider requires prompt_wav.")
        controls = _resolve_controls(
            emo_vector=emo_vector,
            emo_alpha=emo_alpha,
            default_emo_alpha=self._config.emo_alpha,
            use_emo_text=use_emo_text,
            emo_text=emo_text,
            emotion=emotion,
            delivery=delivery,
            intensity=intensity,
        )

        with self._lock:
            temp_path = _temp_wav_path()
            try:
                payload = self._build_payload(
                    text=text,
                    prompt_wav=prompt_wav,
                    output_path=temp_path,
                    emo_audio_prompt=emo_audio_prompt,
                    emo_vector=controls["emo_vector"],
                    emo_alpha=controls["emo_alpha"],
                    use_emo_text=controls["use_emo_text"],
                    emo_text=controls["emo_text"],
                    use_random=use_random,
                    interval_silence=interval_silence,
                    max_text_tokens_per_segment=max_text_tokens_per_segment,
                    generation_kwargs={
                        key: value
                        for key, value in generation_kwargs.items()
                        if value is not None
                    },
                )
                if self._config.runtime == "in_process" or self._model_loader is not None:
                    self._infer_in_process(payload)
                elif self._config.runtime == "worker":
                    self._infer_worker(payload)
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
        emo_audio_prompt: str | None,
        emo_vector: list[float] | None,
        emo_alpha: float,
        use_emo_text: bool,
        emo_text: str | None,
        use_random: bool | None,
        interval_silence: int | None,
        max_text_tokens_per_segment: int | None,
        generation_kwargs: dict[str, object],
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
            "emo_audio_prompt": emo_audio_prompt,
            "emo_vector": emo_vector,
            "emo_alpha": emo_alpha,
            "use_emo_text": use_emo_text,
            "emo_text": emo_text,
            "use_random": bool(use_random),
            "interval_silence": 200 if interval_silence is None else interval_silence,
            "max_text_tokens_per_segment": (
                self._config.max_text_tokens_per_segment
                if max_text_tokens_per_segment is None
                else max_text_tokens_per_segment
            ),
            "generation_kwargs": generation_kwargs,
        }

    def _infer_in_process(self, payload: dict[str, object]) -> None:
        model = self._load_model()
        kwargs = _infer_kwargs(payload)
        model.infer(**kwargs)

    def _infer_worker(self, payload: dict[str, object]) -> None:
        self._load_worker().infer(payload)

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
        return _runner_env(self._config)

    def _load_worker(self) -> Any:
        if self._worker is None or not bool(getattr(self._worker, "is_alive", False)):
            if self._worker_factory is not None:
                self._worker = self._worker_factory(self._config)
            else:
                self._worker = IndexTTS2Worker(self._config)
            start = getattr(self._worker, "start", None)
            if start is not None:
                start()
        return self._worker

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

    @property
    def _loaded(self) -> bool:
        return self._model is not None or bool(
            self._worker is not None and getattr(self._worker, "is_alive", False)
        )

    @property
    def _worker_pid(self) -> int | None:
        if self._worker is None:
            return None
        pid = getattr(self._worker, "pid", None)
        return int(pid) if pid is not None else None


class IndexTTS2Worker:
    def __init__(
        self,
        config: IndexTTS2Config,
        *,
        popen_factory: Callable[..., subprocess.Popen[str]] | None = None,
    ) -> None:
        self._config = config
        self._popen_factory = popen_factory or subprocess.Popen
        self._process: subprocess.Popen[str] | None = None
        self._stdout_queue: queue.Queue[str] = queue.Queue()
        self._stderr_lines: list[str] = []
        self._stderr_lock = Lock()

    @property
    def pid(self) -> int | None:
        return None if self._process is None else self._process.pid

    @property
    def is_alive(self) -> bool:
        return self._process is not None and self._process.poll() is None

    def start(self) -> None:
        if self.is_alive:
            return
        command = [
            self._config.conda_executable,
            "run",
            "--no-capture-output",
            "-n",
            self._config.conda_env,
            "python",
            "-m",
            "serverfactory.providers.indextts2_worker",
        ]
        self._process = self._popen_factory(
            command,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            bufsize=1,
            cwd=str(_repo_root()),
            env=_runner_env(self._config),
            start_new_session=True,
        )
        assert self._process.stdout is not None
        assert self._process.stderr is not None
        Thread(target=self._drain_stdout, args=(self._process.stdout,), daemon=True).start()
        Thread(target=self._drain_stderr, args=(self._process.stderr,), daemon=True).start()
        self._send(
            {
                "type": "init",
                "payload": {
                    "model_dir": str(self._config.path),
                    "config_path": str(self._config.path / "config.yaml"),
                    "vendor_root": str(self._config.vendor_root),
                    "device": self._config.device,
                    "use_fp16": self._config.use_fp16,
                    "use_cuda_kernel": self._config.use_cuda_kernel,
                },
            }
        )
        ready = self._wait_for(
            lambda message: message.get("type") == "ready",
            timeout=self._config.runner_timeout_seconds,
        )
        if not ready.get("ok"):
            self.close()
            raise RuntimeError(f"IndexTTS2 worker failed to start: {ready.get('error')}")

    def infer(self, payload: dict[str, object]) -> None:
        self.start()
        request_id = str(uuid.uuid4())
        self._send({"type": "infer", "id": request_id, "payload": payload})
        result = self._wait_for(
            lambda message: message.get("type") == "result" and message.get("id") == request_id,
            timeout=self._config.runner_timeout_seconds,
        )
        if not result.get("ok"):
            raise RuntimeError(f"IndexTTS2 worker failed: {result.get('error')}")

    def close(self) -> None:
        process = self._process
        if process is None:
            return
        if process.poll() is None:
            try:
                self._send({"type": "shutdown"})
                process.wait(timeout=10)
            except Exception:
                self._terminate_process(process)
        self._process = None

    def _send(self, message: dict[str, object]) -> None:
        process = self._process
        if process is None or process.stdin is None or process.poll() is not None:
            raise RuntimeError("IndexTTS2 worker is not running.")
        process.stdin.write(json.dumps(message, ensure_ascii=False) + "\n")
        process.stdin.flush()

    def _wait_for(
        self,
        predicate: Callable[[dict[str, object]], bool],
        *,
        timeout: float,
    ) -> dict[str, object]:
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            process = self._process
            if process is not None and process.poll() is not None and self._stdout_queue.empty():
                raise RuntimeError(
                    f"IndexTTS2 worker exited with code {process.returncode}: {self._recent_logs()}"
                )
            try:
                line = self._stdout_queue.get(timeout=min(0.1, max(0.01, deadline - time.monotonic())))
            except queue.Empty:
                continue
            try:
                message = json.loads(line)
            except json.JSONDecodeError:
                self._remember_stderr(f"[stdout] {line.strip()}")
                continue
            if isinstance(message, dict) and predicate(message):
                return message
        raise TimeoutError(f"timeout waiting for IndexTTS2 worker: {self._recent_logs()}")

    def _drain_stdout(self, stream: Any) -> None:
        for line in stream:
            self._stdout_queue.put(line)

    def _drain_stderr(self, stream: Any) -> None:
        for line in stream:
            self._remember_stderr(line.rstrip())

    def _remember_stderr(self, line: str) -> None:
        if not line:
            return
        with self._stderr_lock:
            self._stderr_lines.append(line)
            if len(self._stderr_lines) > 200:
                self._stderr_lines = self._stderr_lines[-200:]

    def _recent_logs(self) -> str:
        with self._stderr_lock:
            text = "\n".join(self._stderr_lines[-40:])
        return text[-4000:]

    def _terminate_process(self, process: subprocess.Popen[str]) -> None:
        try:
            if hasattr(os, "killpg") and process.pid is not None:
                os.killpg(process.pid, signal.SIGTERM)
            else:
                process.terminate()
            process.wait(timeout=10)
        except Exception:
            try:
                if hasattr(os, "killpg") and process.pid is not None:
                    os.killpg(process.pid, signal.SIGKILL)
                else:
                    process.kill()
            finally:
                process.wait(timeout=10)


def _infer_kwargs(payload: dict[str, object]) -> dict[str, object]:
    kwargs = {
        "spk_audio_prompt": payload["prompt_wav"],
        "text": payload["text"],
        "output_path": payload["output_path"],
        "emo_audio_prompt": payload.get("emo_audio_prompt"),
        "emo_vector": payload.get("emo_vector"),
        "emo_alpha": payload["emo_alpha"],
        "use_emo_text": payload["use_emo_text"],
        "emo_text": payload.get("emo_text"),
        "use_random": payload["use_random"],
        "interval_silence": payload["interval_silence"],
        "verbose": False,
        "max_text_tokens_per_segment": payload["max_text_tokens_per_segment"],
    }
    generation_kwargs = payload.get("generation_kwargs")
    if isinstance(generation_kwargs, dict):
        kwargs.update(generation_kwargs)
    return kwargs


def _resolve_controls(
    *,
    emo_vector: list[float] | None,
    emo_alpha: float | None,
    default_emo_alpha: float,
    use_emo_text: bool | None,
    emo_text: str | None,
    emotion: str | None,
    delivery: str | None,
    intensity: str | None,
) -> dict[str, object]:
    emotion_key = _normalize_emotion(emotion)
    if emotion_key is not None:
        if emo_vector is not None:
            raise ValueError("Use either emotion or emo_vector, not both.")
        emo_vector = EMOTION_TO_VECTOR[emotion_key]

    delivery_key = _normalize_choice("delivery", delivery, DELIVERY_TO_CN)
    intensity_key = _normalize_choice("intensity", intensity, INTENSITY_TO_ALPHA)
    if delivery_key is not None or intensity_key is not None:
        if emotion_key is None:
            raise ValueError("delivery or intensity requires emotion.")
        delivery_key = delivery_key or "normal"
        intensity_key = intensity_key or "low"
        if emo_text is None:
            emo_text = _build_emo_text(
                emotion=emotion_key,
                delivery=delivery_key,
                intensity=intensity_key,
            )
        if emo_alpha is None:
            emo_alpha = _build_emo_alpha(delivery=delivery_key, intensity=intensity_key)
        if emo_text is not None and use_emo_text is None:
            use_emo_text = True

    return {
        "emo_vector": emo_vector,
        "emo_alpha": default_emo_alpha if emo_alpha is None else emo_alpha,
        "use_emo_text": bool(use_emo_text),
        "emo_text": emo_text,
    }


def _normalize_emotion(value: str | None) -> str | None:
    if value is None or not value.strip():
        return None
    key = value.strip().lower()
    key = EMOTION_ALIASES.get(key, key)
    if key not in EMOTION_TO_VECTOR:
        raise ValueError(
            "unsupported IndexTTS2 emotion: "
            f"{value}. Supported: {', '.join(sorted(EMOTION_TO_VECTOR))}."
        )
    return key


def _normalize_choice(
    name: str,
    value: str | None,
    allowed: dict[str, object],
) -> str | None:
    if value is None or not value.strip():
        return None
    key = value.strip().lower()
    if key not in allowed:
        raise ValueError(f"unsupported IndexTTS2 {name}: {value}. Supported: {', '.join(sorted(allowed))}.")
    return key


def _build_emo_text(*, emotion: str, delivery: str, intensity: str) -> str | None:
    if delivery == "normal" and intensity == "low":
        return None
    return f"请用{DELIVERY_TO_CN[delivery]}、带有{EMOTION_TO_CN[emotion]}情绪的方式说这句话。"


def _build_emo_alpha(*, delivery: str, intensity: str) -> float:
    alpha = INTENSITY_TO_ALPHA[intensity]
    if delivery in {"scream", "shout", "urgent", "crying"}:
        alpha = max(alpha, 0.65)
    return alpha


def _temp_wav_path() -> Path:
    handle = tempfile.NamedTemporaryFile(prefix="serverfactory-indextts2-", suffix=".wav", delete=False)
    handle.close()
    return Path(handle.name)


def _repo_root() -> Path:
    return Path(__file__).resolve().parents[2]


def _runner_env(config: IndexTTS2Config) -> dict[str, str]:
    env = os.environ.copy()
    env["PYTHONPATH"] = _prepend_pythonpath(
        [str(_repo_root()), str(config.vendor_root)],
        env.get("PYTHONPATH"),
    )
    env["PYTHONUNBUFFERED"] = "1"
    env.setdefault("MPLCONFIGDIR", "/tmp/mpl")
    env.setdefault("NUMBA_CACHE_DIR", "/tmp/numba-cache")
    env.setdefault("HF_HUB_OFFLINE", "1")
    env.setdefault("TRANSFORMERS_OFFLINE", "1")
    return env


def _prepend_pythonpath(paths: list[str], existing: str | None) -> str:
    parts = [path for path in paths if path]
    if existing:
        parts.append(existing)
    return os.pathsep.join(parts)
