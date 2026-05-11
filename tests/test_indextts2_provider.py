from __future__ import annotations

from pathlib import Path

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
