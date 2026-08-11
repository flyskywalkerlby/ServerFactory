from __future__ import annotations

import json
from pathlib import Path
from subprocess import CompletedProcess

import pytest

from serverfactory.config import IndexTTS2Config
from serverfactory.providers.indextts2 import IndexTTS2Provider


class FakeIndexTTS2:
    def __init__(self) -> None:
        self.infer_calls: list[dict[str, object]] = []

    def infer(self, **kwargs: object) -> str:
        self.infer_calls.append(kwargs)
        output_path = Path(str(kwargs["output_path"]))
        output_path.write_bytes(b"fake-index-wav")
        return str(output_path)


class FakeIndexTTS2Worker:
    def __init__(self) -> None:
        self.infer_calls: list[dict[str, object]] = []
        self.close_calls = 0
        self.pid = 1234
        self.alive = True

    @property
    def is_alive(self) -> bool:
        return self.alive

    def infer(self, payload: dict[str, object]) -> None:
        self.infer_calls.append(payload)
        output_path = Path(str(payload["output_path"]))
        output_path.write_bytes(f"fake-worker-index-wav-{len(self.infer_calls)}".encode())

    def close(self) -> None:
        self.close_calls += 1
        self.alive = False


def test_indextts2_provider_lazy_loads_and_returns_wav_bytes(tmp_path: Path) -> None:
    fake_model = FakeIndexTTS2()
    config = IndexTTS2Config(
        path=tmp_path / "model",
        vendor_root=tmp_path / "vendor",
        device="cpu",
        use_fp16=True,
        use_cuda_kernel=False,
        emo_alpha=0.55,
        max_text_tokens_per_segment=120,
    )
    provider = IndexTTS2Provider(config, model_loader=lambda cfg: fake_model)

    assert provider.metadata.id == "indextts2"
    assert provider.metadata.loaded is False

    audio, media_type = provider.synthesize(
        "到！",
        prompt_wav="/tmp/prompt.wav",
        emo_vector=[0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.9],
        emo_alpha=0.7,
        use_emo_text=True,
        emo_text="请开心地说。",
        max_text_tokens_per_segment=88,
    )

    assert audio == b"fake-index-wav"
    assert media_type == "audio/wav"
    assert provider.metadata.loaded is True
    assert len(fake_model.infer_calls) == 1
    call = fake_model.infer_calls[0]
    assert call["spk_audio_prompt"] == "/tmp/prompt.wav"
    assert call["text"] == "到！"
    assert call["emo_vector"] == [0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.9]
    assert call["emo_alpha"] == 0.7
    assert call["use_emo_text"] is True
    assert call["emo_text"] == "请开心地说。"
    assert call["max_text_tokens_per_segment"] == 88
    assert call["verbose"] is False
    assert Path(str(call["output_path"])).suffix == ".wav"
    assert not Path(str(call["output_path"])).exists()


def test_indextts2_provider_loads_worker_and_reuses_it_for_requests(tmp_path: Path) -> None:
    fake_worker = FakeIndexTTS2Worker()
    created_configs = []
    provider = IndexTTS2Provider(
        IndexTTS2Config(
            path=tmp_path / "model",
            vendor_root=tmp_path / "vendor",
            runtime="worker",
            emo_alpha=0.55,
            max_text_tokens_per_segment=120,
        ),
        worker_factory=lambda cfg: created_configs.append(cfg) or fake_worker,
    )

    load_result = provider.load()
    first_audio, first_media_type = provider.synthesize("第一句", prompt_wav="/tmp/prompt.wav")
    second_audio, second_media_type = provider.synthesize("第二句", prompt_wav="/tmp/prompt.wav")

    assert load_result == {
        "ok": True,
        "backend": "indextts2",
        "action": "load",
        "loaded_before": False,
        "loaded_after": True,
        "runtime": "worker",
        "load_scope": "worker",
        "worker_pid": 1234,
    }
    assert first_audio == b"fake-worker-index-wav-1"
    assert second_audio == b"fake-worker-index-wav-2"
    assert first_media_type == "audio/wav"
    assert second_media_type == "audio/wav"
    assert provider.metadata.loaded is True
    assert len(created_configs) == 1
    assert len(fake_worker.infer_calls) == 2
    assert fake_worker.infer_calls[0]["text"] == "第一句"
    assert fake_worker.infer_calls[1]["text"] == "第二句"


def test_indextts2_provider_uses_config_defaults(tmp_path: Path) -> None:
    fake_model = FakeIndexTTS2()
    provider = IndexTTS2Provider(
        IndexTTS2Config(
            path=tmp_path / "model",
            vendor_root=tmp_path / "vendor",
            emo_alpha=0.55,
            max_text_tokens_per_segment=120,
        ),
        model_loader=lambda cfg: fake_model,
    )

    provider.synthesize("到！", prompt_wav="/tmp/prompt.wav")

    call = fake_model.infer_calls[0]
    assert call["emo_vector"] is None
    assert call["emo_alpha"] == 0.55
    assert call["use_emo_text"] is False
    assert call["emo_text"] is None
    assert call["max_text_tokens_per_segment"] == 120


def test_indextts2_provider_runs_default_subprocess_runtime(tmp_path: Path) -> None:
    calls: list[dict[str, object]] = []

    def fake_runner(command, **kwargs):
        payload = json.loads(str(kwargs["input"]))
        Path(payload["output_path"]).write_bytes(b"fake-subprocess-index-wav")
        calls.append({"command": command, "kwargs": kwargs, "payload": payload})
        return CompletedProcess(command, 0, stdout="ok", stderr="")

    provider = IndexTTS2Provider(
        IndexTTS2Config(
            path=tmp_path / "model",
            vendor_root=tmp_path / "vendor",
            runtime="subprocess",
            conda_env="indextts-test",
            conda_executable="/opt/conda/bin/conda",
            runner_timeout_seconds=12.0,
            emo_alpha=0.55,
            max_text_tokens_per_segment=120,
        ),
        command_runner=fake_runner,
    )

    audio, media_type = provider.synthesize(
        "到！",
        prompt_wav="/tmp/prompt.wav",
        emo_vector=[0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.9],
        emo_alpha=0.7,
        use_emo_text=True,
        emo_text="请开心地说。",
        max_text_tokens_per_segment=88,
    )

    assert audio == b"fake-subprocess-index-wav"
    assert media_type == "audio/wav"
    assert provider.metadata.loaded is False
    assert len(calls) == 1
    call = calls[0]
    assert call["command"] == [
        "/opt/conda/bin/conda",
        "run",
        "--no-capture-output",
        "-n",
        "indextts-test",
        "python",
        "-m",
        "serverfactory.providers.indextts2_runner",
    ]
    assert call["kwargs"]["timeout"] == 12.0
    assert call["kwargs"]["text"] is True
    assert call["kwargs"]["capture_output"] is True
    assert call["kwargs"]["check"] is False
    assert str(tmp_path / "vendor") in call["kwargs"]["env"]["PYTHONPATH"]
    assert call["payload"]["model_dir"] == str(tmp_path / "model")
    assert call["payload"]["vendor_root"] == str(tmp_path / "vendor")
    assert call["payload"]["prompt_wav"] == "/tmp/prompt.wav"
    assert call["payload"]["text"] == "到！"
    assert call["payload"]["emo_vector"] == [0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.9]
    assert call["payload"]["emo_alpha"] == 0.7
    assert call["payload"]["use_emo_text"] is True
    assert call["payload"]["emo_text"] == "请开心地说。"
    assert call["payload"]["max_text_tokens_per_segment"] == 88


def test_indextts2_provider_surfaces_subprocess_failures(tmp_path: Path) -> None:
    def fake_runner(command, **kwargs):
        return CompletedProcess(command, 1, stdout="", stderr="runtime exploded")

    provider = IndexTTS2Provider(
        IndexTTS2Config(
            path=tmp_path / "model",
            vendor_root=tmp_path / "vendor",
            runtime="subprocess",
        ),
        command_runner=fake_runner,
    )

    with pytest.raises(RuntimeError, match="runtime exploded"):
        provider.synthesize("到！", prompt_wav="/tmp/prompt.wav")


def test_indextts2_provider_resolves_predefined_emotion_and_delivery(tmp_path: Path) -> None:
    fake_model = FakeIndexTTS2()
    provider = IndexTTS2Provider(
        IndexTTS2Config(path=tmp_path, runtime="in_process"),
        model_loader=lambda _: fake_model,
    )

    audio, media_type = provider.synthesize(
        "快躲起来！",
        prompt_wav="/srv/prompt.wav",
        emotion="fear",
        delivery="urgent",
        intensity="high",
    )

    assert audio == b"fake-index-wav"
    assert media_type == "audio/wav"
    call = fake_model.infer_calls[0]
    assert call["spk_audio_prompt"] == "/srv/prompt.wav"
    assert call["emo_vector"] == [0.0, 0.1, 0.2, 0.9, 0.0, 0.1, 0.1, 0.0]
    assert call["emo_alpha"] == 0.75
    assert call["use_emo_text"] is True
    assert call["emo_text"] == "请用急促地说、带有恐惧情绪的方式说这句话。"


def test_indextts2_provider_forwards_emotion_audio_and_generation_kwargs(tmp_path: Path) -> None:
    fake_model = FakeIndexTTS2()
    provider = IndexTTS2Provider(
        IndexTTS2Config(path=tmp_path, runtime="in_process"),
        model_loader=lambda _: fake_model,
    )

    provider.synthesize(
        "到！",
        prompt_wav="/srv/prompt.wav",
        emo_audio_prompt="/srv/emo.wav",
        emo_alpha=0.8,
        use_random=True,
        interval_silence=180,
        top_p=0.9,
        top_k=12,
        temperature=0.7,
        max_mel_tokens=1200,
    )

    call = fake_model.infer_calls[0]
    assert call["emo_audio_prompt"] == "/srv/emo.wav"
    assert call["emo_alpha"] == 0.8
    assert call["use_random"] is True
    assert call["interval_silence"] == 180
    assert call["top_p"] == 0.9
    assert call["top_k"] == 12
    assert call["temperature"] == 0.7
    assert call["max_mel_tokens"] == 1200


def test_indextts2_provider_rejects_unknown_emotion(tmp_path: Path) -> None:
    provider = IndexTTS2Provider(
        IndexTTS2Config(path=tmp_path, runtime="in_process"),
        model_loader=lambda _: FakeIndexTTS2(),
    )

    with pytest.raises(ValueError, match="unsupported IndexTTS2 emotion"):
        provider.synthesize("到！", prompt_wav="/srv/prompt.wav", emotion="unknown")
