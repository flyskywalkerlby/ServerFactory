from __future__ import annotations

from io import BytesIO
from threading import Lock
from typing import Any, Callable

from serverfactory.config import VoxCPM2Config
from serverfactory.providers.base import ModelMetadata, ProviderBase, release_python_memory


class VoxCPM2Provider(ProviderBase):
    def __init__(
        self,
        config: VoxCPM2Config,
        *,
        model_id: str = "voxcpm2-tts",
        model_loader: Callable[[VoxCPM2Config], Any] | None = None,
        soundfile_module: Any | None = None,
    ) -> None:
        self._config = config
        self._model_id = model_id
        self._model_loader = model_loader
        self._soundfile = soundfile_module
        self._model: Any | None = None
        self._lock = Lock()

    @property
    def metadata(self) -> ModelMetadata:
        return ModelMetadata(
            id=self._model_id,
            modality="tts",
            backend="voxcpm",
            loaded=self._model is not None,
            description="Local VoxCPM2 text-to-speech model",
            defaults={
                "response_format": "wav",
                "cfg_value": self._config.cfg_value,
                "inference_timesteps": self._config.inference_timesteps,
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
                "backend": "voxcpm",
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
                "backend": "voxcpm",
                "action": "unload" if loaded_before else "noop",
                "loaded_before": loaded_before,
                "loaded_after": self._model is not None,
            }

    def synthesize(
        self,
        text: str,
        *,
        response_format: str = "wav",
        cfg_value: float | None = None,
        inference_timesteps: int | None = None,
        reference_wav_path: str | None = None,
        prompt_wav_path: str | None = None,
        prompt_wav: str | None = None,
        prompt_text: str | None = None,
        voice_instruction: str | None = None,
        normalize: bool | None = None,
        denoise: bool | None = None,
        min_len: int | None = None,
        max_len: int | None = None,
        retry_badcase: bool | None = None,
        retry_badcase_max_times: int | None = None,
        retry_badcase_ratio_threshold: float | None = None,
        **_: object,
    ) -> tuple[bytes, str]:
        if response_format != "wav":
            raise ValueError("VoxCPM2Provider only supports response_format='wav'.")

        with self._lock:
            model = self._load_model()
            generate_kwargs: dict[str, object] = {
                "text": _apply_voice_instruction(text, voice_instruction),
                "cfg_value": self._config.cfg_value if cfg_value is None else cfg_value,
                "inference_timesteps": (
                    self._config.inference_timesteps
                    if inference_timesteps is None
                    else inference_timesteps
                ),
            }
            optional = {
                "reference_wav_path": reference_wav_path,
                "prompt_wav_path": prompt_wav_path or prompt_wav,
                "prompt_text": prompt_text,
                "normalize": normalize,
                "denoise": denoise,
                "min_len": min_len,
                "max_len": max_len,
                "retry_badcase": retry_badcase,
                "retry_badcase_max_times": retry_badcase_max_times,
                "retry_badcase_ratio_threshold": retry_badcase_ratio_threshold,
            }
            for key, value in optional.items():
                if value is not None:
                    generate_kwargs[key] = value
            wav = model.generate(**generate_kwargs)
            sample_rate = int(model.tts_model.sample_rate)
            output = BytesIO()
            self._load_soundfile().write(output, wav, sample_rate, format="WAV")
            return output.getvalue(), "audio/wav"

    def _load_model(self) -> Any:
        if self._model is None:
            if self._model_loader is not None:
                self._model = self._model_loader(self._config)
            else:
                from voxcpm import VoxCPM

                self._model = VoxCPM.from_pretrained(
                    str(self._config.path),
                    load_denoiser=self._config.load_denoiser,
                    optimize=self._config.optimize,
                )
        return self._model

    def _load_soundfile(self) -> Any:
        if self._soundfile is None:
            import soundfile

            self._soundfile = soundfile
        return self._soundfile


def _apply_voice_instruction(text: str, voice_instruction: str | None) -> str:
    if voice_instruction is None or not voice_instruction.strip():
        return text
    instruction = voice_instruction.strip()
    if instruction.startswith("(") and instruction.endswith(")"):
        return f"{instruction}{text}"
    return f"({instruction}){text}"
