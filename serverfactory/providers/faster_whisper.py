from __future__ import annotations

from threading import Lock
from typing import Any

from serverfactory.config import FasterWhisperConfig
from serverfactory.providers.base import ModelMetadata, ProviderBase, release_python_memory


class FasterWhisperProvider(ProviderBase):
    def __init__(
        self,
        config: FasterWhisperConfig,
        *,
        model_id: str = "faster-whisper-large-v3",
        model_cls: Any | None = None,
    ) -> None:
        self._config = config
        self._model_id = model_id
        self._model_cls = model_cls
        self._model: Any | None = None
        self._lock = Lock()

    @property
    def metadata(self) -> ModelMetadata:
        return ModelMetadata(
            id=self._model_id,
            modality="asr",
            backend="faster-whisper",
            loaded=self._model is not None,
            description="Local faster-whisper large-v3 speech recognition model",
            defaults={
                "language": self._config.language,
                "beam_size": self._config.beam_size,
                "vad_filter": self._config.vad_filter,
            },
        )

    def health(self) -> dict[str, object]:
        return {
            "ok": self._config.path.exists(),
            "path": str(self._config.path),
            "path_exists": self._config.path.exists(),
            "loaded": self._model is not None,
        }

    def load(self) -> dict[str, object]:
        with self._lock:
            loaded_before = self._model is not None
            self._load_model()
            return {
                "ok": True,
                "backend": "faster-whisper",
                "action": "load",
                "loaded_before": loaded_before,
                "loaded_after": self._model is not None,
                "load_scope": "model",
            }

    def unload(self) -> dict[str, object]:
        with self._lock:
            loaded_before = self._model is not None
            self._model = None
            release_python_memory()
            return {
                "ok": True,
                "backend": "faster-whisper",
                "action": "unload" if loaded_before else "noop",
                "loaded_before": loaded_before,
                "loaded_after": self._model is not None,
            }

    def transcribe(
        self,
        audio_path: str,
        *,
        language: str | None = None,
        beam_size: int | None = None,
        **_: object,
    ) -> dict[str, object]:
        with self._lock:
            model = self._load_model()
            segments_iter, info = model.transcribe(
                audio_path,
                language=self._config.language if language is None else language,
                beam_size=self._config.beam_size if beam_size is None else beam_size,
                vad_filter=self._config.vad_filter,
                vad_parameters={"min_silence_duration_ms": 500},
            )
            segments = []
            texts = []
            for index, segment in enumerate(segments_iter, start=1):
                text = segment.text.strip()
                if not text:
                    continue
                segments.append(
                    {
                        "id": index,
                        "start": segment.start,
                        "end": segment.end,
                        "text": text,
                    }
                )
                texts.append(text)

            return {
                "text": " ".join(texts),
                "language": info.language,
                "language_probability": info.language_probability,
                "duration": info.duration,
                "duration_after_vad": getattr(info, "duration_after_vad", None),
                "segments": segments,
            }

    def _load_model(self) -> Any:
        if self._model is None:
            model_cls = self._model_cls
            if model_cls is None:
                from faster_whisper import WhisperModel

                model_cls = WhisperModel
            self._model = model_cls(
                str(self._config.path),
                device=self._config.device,
                compute_type=self._config.compute_type,
                local_files_only=True,
            )
        return self._model
