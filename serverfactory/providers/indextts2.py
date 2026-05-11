from __future__ import annotations

import sys
import tempfile
from pathlib import Path
from threading import Lock
from typing import Any, Callable

from serverfactory.config import IndexTTS2Config
from serverfactory.providers.base import ModelMetadata, ProviderBase


class IndexTTS2Provider(ProviderBase):
    def __init__(
        self,
        config: IndexTTS2Config,
        *,
        model_id: str = "indextts2",
        model_loader: Callable[[IndexTTS2Config], Any] | None = None,
    ) -> None:
        self._config = config
        self._model_id = model_id
        self._model_loader = model_loader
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
            "loaded": self._model is not None,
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
            model = self._load_model()
            temp_path = _temp_wav_path()
            try:
                model.infer(
                    spk_audio_prompt=prompt_wav,
                    text=text,
                    output_path=str(temp_path),
                    emo_vector=emo_vector,
                    emo_alpha=self._config.emo_alpha if emo_alpha is None else emo_alpha,
                    use_emo_text=bool(use_emo_text),
                    emo_text=emo_text,
                    verbose=False,
                    max_text_tokens_per_segment=(
                        self._config.max_text_tokens_per_segment
                        if max_text_tokens_per_segment is None
                        else max_text_tokens_per_segment
                    ),
                )
                return temp_path.read_bytes(), "audio/wav"
            finally:
                temp_path.unlink(missing_ok=True)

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
