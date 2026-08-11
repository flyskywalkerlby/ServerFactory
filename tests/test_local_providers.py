from __future__ import annotations

from pathlib import Path

from serverfactory.config import FasterWhisperConfig, VoxCPM2Config
from serverfactory.providers.faster_whisper import FasterWhisperProvider
from serverfactory.providers.voxcpm2 import VoxCPM2Provider


class FakeVoxModel:
    def __init__(self) -> None:
        self.generate_calls: list[dict[str, object]] = []
        self.tts_model = type("TTSModel", (), {"sample_rate": 48000})()

    def generate(self, **kwargs: object) -> list[float]:
        self.generate_calls.append(kwargs)
        return [0.0, 0.1, -0.1]


class FakeSoundFile:
    def __init__(self) -> None:
        self.write_calls: list[dict[str, object]] = []

    def write(self, file: object, data: object, samplerate: int, format: str) -> None:
        self.write_calls.append(
            {"file": file, "data": data, "samplerate": samplerate, "format": format}
        )
        file.write(b"fake-wav")


class FakeWhisperSegment:
    def __init__(self, start: float, end: float, text: str) -> None:
        self.start = start
        self.end = end
        self.text = text


class FakeWhisperInfo:
    language = "en"
    language_probability = 0.98
    duration = 2.5
    duration_after_vad = 2.0


class FakeWhisperModel:
    instances: list["FakeWhisperModel"] = []

    def __init__(self, model_path: str, **kwargs: object) -> None:
        self.model_path = model_path
        self.kwargs = kwargs
        self.transcribe_calls: list[dict[str, object]] = []
        FakeWhisperModel.instances.append(self)

    def transcribe(self, audio_path: str, **kwargs: object) -> tuple[list[FakeWhisperSegment], FakeWhisperInfo]:
        self.transcribe_calls.append({"audio_path": audio_path, **kwargs})
        return [
            FakeWhisperSegment(0.0, 1.0, " hello "),
            FakeWhisperSegment(1.0, 2.5, "world"),
        ], FakeWhisperInfo()


def test_voxcpm2_provider_lazy_loads_and_writes_wav_bytes() -> None:
    fake_model = FakeVoxModel()
    fake_sf = FakeSoundFile()
    provider = VoxCPM2Provider(
        VoxCPM2Config(path=Path("/models/tts"), cfg_value=2.0, inference_timesteps=10),
        model_loader=lambda config: fake_model,
        soundfile_module=fake_sf,
    )

    assert provider.metadata.loaded is False

    audio, media_type = provider.synthesize("dao", cfg_value=1.5, inference_timesteps=6)

    assert provider.metadata.loaded is True
    assert media_type == "audio/wav"
    assert audio == b"fake-wav"
    assert fake_model.generate_calls == [
        {"text": "dao", "cfg_value": 1.5, "inference_timesteps": 6}
    ]
    assert fake_sf.write_calls[0]["samplerate"] == 48000
    assert fake_sf.write_calls[0]["format"] == "WAV"


def test_voxcpm2_provider_forwards_reference_prompt_and_control_params() -> None:
    fake_model = FakeVoxModel()
    provider = VoxCPM2Provider(
        VoxCPM2Config(path=Path("/models/tts")),
        model_loader=lambda config: fake_model,
        soundfile_module=FakeSoundFile(),
    )

    provider.synthesize(
        "新的目标文本。",
        reference_wav_path="/tmp/reference.wav",
        prompt_wav_path="/tmp/prompt.wav",
        prompt_text="参考音频逐字稿。",
        voice_instruction="年轻女性，温柔，语速稍慢",
        cfg_value=1.7,
        inference_timesteps=12,
        normalize=True,
        denoise=True,
        min_len=4,
        max_len=512,
        retry_badcase=False,
        retry_badcase_max_times=2,
        retry_badcase_ratio_threshold=4.5,
    )

    assert fake_model.generate_calls == [
        {
            "text": "(年轻女性，温柔，语速稍慢)新的目标文本。",
            "cfg_value": 1.7,
            "inference_timesteps": 12,
            "reference_wav_path": "/tmp/reference.wav",
            "prompt_wav_path": "/tmp/prompt.wav",
            "prompt_text": "参考音频逐字稿。",
            "normalize": True,
            "denoise": True,
            "min_len": 4,
            "max_len": 512,
            "retry_badcase": False,
            "retry_badcase_max_times": 2,
            "retry_badcase_ratio_threshold": 4.5,
        }
    ]


def test_voxcpm2_provider_load_preloads_model_without_generating_audio() -> None:
    fake_model = FakeVoxModel()
    load_calls = []
    provider = VoxCPM2Provider(
        VoxCPM2Config(path=Path("/models/tts")),
        model_loader=lambda config: load_calls.append(config) or fake_model,
        soundfile_module=FakeSoundFile(),
    )

    result = provider.load()

    assert provider.metadata.loaded is True
    assert load_calls == [provider._config]
    assert fake_model.generate_calls == []
    assert result == {
        "ok": True,
        "backend": "voxcpm",
        "action": "load",
        "loaded_before": False,
        "loaded_after": True,
        "load_scope": "model",
    }


def test_faster_whisper_provider_lazy_loads_and_formats_segments() -> None:
    FakeWhisperModel.instances = []
    provider = FasterWhisperProvider(
        FasterWhisperConfig(
            path=Path("/models/asr"),
            device="cpu",
            compute_type="int8",
            language="zh",
            beam_size=5,
        ),
        model_cls=FakeWhisperModel,
    )

    assert provider.metadata.loaded is False

    result = provider.transcribe("/tmp/audio.wav", language="en", beam_size=3)

    assert provider.metadata.loaded is True
    assert FakeWhisperModel.instances[0].model_path == "/models/asr"
    assert FakeWhisperModel.instances[0].kwargs == {
        "device": "cpu",
        "compute_type": "int8",
        "local_files_only": True,
    }
    assert FakeWhisperModel.instances[0].transcribe_calls == [
        {
            "audio_path": "/tmp/audio.wav",
            "language": "en",
            "beam_size": 3,
            "vad_filter": True,
            "vad_parameters": {"min_silence_duration_ms": 500},
        }
    ]
    assert result == {
        "text": "hello world",
        "language": "en",
        "language_probability": 0.98,
        "duration": 2.5,
        "duration_after_vad": 2.0,
        "segments": [
            {"id": 1, "start": 0.0, "end": 1.0, "text": "hello"},
            {"id": 2, "start": 1.0, "end": 2.5, "text": "world"},
        ],
    }


def test_faster_whisper_provider_load_preloads_model_without_transcribing() -> None:
    FakeWhisperModel.instances = []
    provider = FasterWhisperProvider(
        FasterWhisperConfig(path=Path("/models/asr"), device="cpu", compute_type="int8"),
        model_cls=FakeWhisperModel,
    )

    result = provider.load()

    assert provider.metadata.loaded is True
    assert len(FakeWhisperModel.instances) == 1
    assert FakeWhisperModel.instances[0].transcribe_calls == []
    assert result == {
        "ok": True,
        "backend": "faster-whisper",
        "action": "load",
        "loaded_before": False,
        "loaded_after": True,
        "load_scope": "model",
    }
