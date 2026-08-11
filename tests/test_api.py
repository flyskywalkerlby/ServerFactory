from __future__ import annotations

import base64
from dataclasses import replace
from pathlib import Path

from fastapi.testclient import TestClient

from serverfactory.api import create_app
from serverfactory.config import DEFAULT_API_TOKEN, Settings
from serverfactory.providers.base import ModelMetadata, ProviderBase
from serverfactory.registry import ModelRegistry


class FakeTTSProvider(ProviderBase):
    def __init__(self) -> None:
        self.calls: list[dict[str, object]] = []
        self.unload_calls = 0
        self.load_calls = 0

    @property
    def metadata(self) -> ModelMetadata:
        return ModelMetadata(
            id="fake-tts",
            modality="tts",
            backend="fake",
            loaded=True,
            defaults={"response_format": "wav"},
        )

    def health(self) -> dict[str, object]:
        return {"ok": True}

    def synthesize(self, text: str, **kwargs: object) -> tuple[bytes, str]:
        call = {"text": text, **kwargs}
        for key in ("reference_wav_path", "prompt_wav_path", "prompt_wav", "emo_audio_prompt"):
            path = kwargs.get(key)
            if path and Path(str(path)).exists():
                call[f"{key}_bytes"] = Path(str(path)).read_bytes()
        self.calls.append(call)
        return f"wav:{text}:{kwargs.get('cfg_value')}".encode(), "audio/wav"

    def unload(self) -> dict[str, object]:
        self.unload_calls += 1
        return {
            "ok": True,
            "backend": "fake",
            "action": "unload",
            "loaded_before": True,
            "loaded_after": False,
        }

    def load(self) -> dict[str, object]:
        self.load_calls += 1
        return {
            "ok": True,
            "backend": "fake",
            "action": "load",
            "loaded_before": False,
            "loaded_after": True,
        }


class FakeASRProvider(ProviderBase):
    @property
    def metadata(self) -> ModelMetadata:
        return ModelMetadata(id="fake-asr", modality="asr", backend="fake", loaded=True)

    def health(self) -> dict[str, object]:
        return {"ok": True}

    def transcribe(self, audio_path: str, **kwargs: object) -> dict[str, object]:
        assert audio_path
        return {
            "text": f"transcribed:{kwargs.get('language')}",
            "language": kwargs.get("language"),
            "duration": 1.25,
            "segments": [{"id": 1, "start": 0.0, "end": 1.25, "text": "hello"}],
        }


class FakeVisionProvider(ProviderBase):
    def __init__(self) -> None:
        self.calls: list[dict[str, object]] = []

    @property
    def metadata(self) -> ModelMetadata:
        return ModelMetadata(id="fake-vision", modality="vision", backend="fake", loaded=True)

    def health(self) -> dict[str, object]:
        return {"ok": True}

    def segment_image(
        self,
        image_bytes: bytes,
        *,
        prompt: str,
        confidence_threshold: float | None = None,
    ) -> dict[str, object]:
        self.calls.append(
            {
                "image_bytes": image_bytes,
                "prompt": prompt,
                "confidence_threshold": confidence_threshold,
            }
        )
        return {
            "width": 2,
            "height": 2,
            "count": 1,
            "segments": [
                {
                    "index": 0,
                    "score": 0.875,
                    "box": [0.0, 0.0, 1.0, 1.0],
                    "mask_png": b"fake-mask-png",
                }
            ],
        }


class FakeWorkflowProvider(ProviderBase):
    def __init__(self) -> None:
        self.calls: list[dict[str, object]] = []

    @property
    def metadata(self) -> ModelMetadata:
        return ModelMetadata(id="fake-workflow", modality="workflow", backend="fake", loaded=True)

    def health(self) -> dict[str, object]:
        return {"ok": True}

    def run_workflow(self, workflow_bytes: bytes, **kwargs: object) -> dict[str, object]:
        self.calls.append({"workflow_bytes": workflow_bytes, **kwargs})
        return {
            "prompt_id": "prompt-1",
            "status": {"status_str": "success"},
            "staged_inputs": [],
            "outputs": [
                {
                    "node_id": "22",
                    "kind": "images",
                    "filename": "ComfyUI_00001_.png",
                    "subfolder": "",
                    "type": "output",
                    "size_bytes": 16,
                    "content_base64": "ZmFrZS1pbWFnZS1ieXRlcw==",
                }
            ],
        }


class FakeImageGenerationProvider(ProviderBase):
    def __init__(self) -> None:
        self.calls: list[dict[str, object]] = []

    @property
    def metadata(self) -> ModelMetadata:
        return ModelMetadata(
            id="fake-image-generation",
            modality="image-generation",
            backend="fake",
            loaded=True,
        )

    def health(self) -> dict[str, object]:
        return {"ok": True}

    def generate_image(self, **kwargs: object) -> dict[str, object]:
        self.calls.append(kwargs)
        return {
            "prompt_id": "prompt-1",
            "status": {"status_str": "success"},
            "parameters": {
                "prompt": kwargs["prompt"],
                "negative_prompt": kwargs["negative_prompt"],
                "width": kwargs["width"],
                "height": kwargs["height"],
                "seed": kwargs["seed"],
                "steps": kwargs["steps"],
                "cfg": kwargs["cfg"],
                "denoise": kwargs["denoise"],
                "batch_size": kwargs["batch_size"],
                "filename_prefix": kwargs["filename_prefix"],
            },
            "outputs": [
                {
                    "node_id": "22",
                    "kind": "images",
                    "filename": "zimage_00001_.png",
                    "subfolder": "",
                    "type": "output",
                    "size_bytes": 15,
                    "content_base64": "ZmFrZS16aW1hZ2UtcG5n",
                }
            ],
        }


class FakeImageEditProvider(ProviderBase):
    def __init__(self) -> None:
        self.calls: list[dict[str, object]] = []

    @property
    def metadata(self) -> ModelMetadata:
        return ModelMetadata(
            id="fake-image-edit",
            modality="image-edit",
            backend="fake",
            loaded=True,
        )

    def health(self) -> dict[str, object]:
        return {"ok": True}

    def edit_image(self, **kwargs: object) -> dict[str, object]:
        self.calls.append(kwargs)
        return {
            "prompt_id": "prompt-1",
            "status": {"status_str": "success"},
            "parameters": {
                "prompt": kwargs["prompt"],
                "negative_prompt": kwargs["negative_prompt"],
                "seed": kwargs["seed"],
                "steps": kwargs["steps"],
                "cfg": kwargs["cfg"],
                "denoise": kwargs["denoise"],
                "megapixels": kwargs["megapixels"],
                "batch_size": kwargs["batch_size"],
                "filename_prefix": kwargs["filename_prefix"],
                "staged_input": "serverfactory/zimage-i2i/uploaded.png",
            },
            "outputs": [
                {
                    "node_id": "22",
                    "kind": "images",
                    "filename": "zimage_i2i_00001_.png",
                    "subfolder": "",
                    "type": "output",
                    "size_bytes": 19,
                    "content_base64": "ZmFrZS16aW1hZ2UtaTJp",
                }
            ],
        }


class FakeVideoProvider(ProviderBase):
    def __init__(self) -> None:
        self.calls: list[dict[str, object]] = []

    @property
    def metadata(self) -> ModelMetadata:
        return ModelMetadata(
            id="fake-video",
            modality="video",
            backend="fake",
            loaded=True,
        )

    def health(self) -> dict[str, object]:
        return {"ok": True}

    def generate_video(self, **kwargs: object) -> dict[str, object]:
        self.calls.append(kwargs)
        return {
            "prompt_id": "prompt-1",
            "status": {"status_str": "success"},
            "parameters": {
                "positive_prompt": kwargs["positive_prompt"],
                "negative_prompt": kwargs["negative_prompt"],
                "seconds": kwargs["seconds"],
                "frames": kwargs["frames"],
                "fps": kwargs["fps"],
                "width": kwargs["width"],
                "height": kwargs["height"],
                "seed": kwargs["seed"],
                "steps": kwargs["steps"],
                "filename_prefix": kwargs["filename_prefix"],
            },
            "outputs": [
                {
                    "node_id": "161",
                    "kind": "gifs",
                    "filename": "ltx23_00001.mp4",
                    "subfolder": "serverfactory\\ltx23",
                    "type": "output",
                    "size_bytes": 14,
                    "content_base64": "ZmFrZS1sdHgyMy1tcDQ=",
                }
            ],
        }


class FakeBlenderProvider(ProviderBase):
    def __init__(self) -> None:
        self.calls: list[dict[str, object]] = []

    @property
    def metadata(self) -> ModelMetadata:
        return ModelMetadata(
            id="fake-blender",
            modality="blender",
            backend="fake",
            loaded=False,
        )

    def health(self) -> dict[str, object]:
        return {"ok": True}

    def run_script(self, **kwargs: object) -> dict[str, object]:
        self.calls.append(kwargs)
        return {
            "run_id": "run-1",
            "status": "success",
            "exit_code": 0,
            "duration_seconds": 1.25,
            "run_dir": "/server/runs/blender/run-1",
            "parameters": {"camera": "front"},
            "outputs": [
                {
                    "filename": "render.png",
                    "relative_path": "render.png",
                    "size_bytes": 15,
                    "server_path": "/server/runs/blender/run-1/outputs/render.png",
                    "content_base64": "ZmFrZS1yZW5kZXI=",
                }
            ],
            "stdout_tail": "rendered\n",
            "stderr_tail": "",
        }


def make_client(settings: Settings | None = None) -> TestClient:
    registry = ModelRegistry()
    registry.register(FakeTTSProvider())
    registry.register(FakeASRProvider())
    return TestClient(create_app(settings or Settings(), registry))


def make_tts_client(provider: FakeTTSProvider, settings: Settings | None = None) -> TestClient:
    registry = ModelRegistry()
    registry.register(provider)
    return TestClient(create_app(settings or Settings(), registry))


def make_vision_client(provider: FakeVisionProvider) -> TestClient:
    registry = ModelRegistry()
    registry.register(provider)
    return TestClient(create_app(Settings(), registry))


def make_workflow_client(provider: FakeWorkflowProvider) -> TestClient:
    registry = ModelRegistry()
    registry.register(provider)
    return TestClient(create_app(Settings(), registry))


def make_image_generation_client(provider: FakeImageGenerationProvider) -> TestClient:
    registry = ModelRegistry()
    registry.register(provider)
    return TestClient(create_app(Settings(), registry))


def make_image_edit_client(provider: FakeImageEditProvider) -> TestClient:
    registry = ModelRegistry()
    registry.register(provider)
    return TestClient(create_app(Settings(), registry))


def make_video_client(provider: FakeVideoProvider) -> TestClient:
    registry = ModelRegistry()
    registry.register(provider)
    return TestClient(create_app(Settings(), registry))


def make_blender_client(provider: FakeBlenderProvider) -> TestClient:
    registry = ModelRegistry()
    registry.register(provider)
    return TestClient(create_app(Settings(), registry))


def make_help_client() -> TestClient:
    registry = ModelRegistry()
    registry.register(FakeTTSProvider())
    registry.register(FakeASRProvider())
    registry.register(FakeVisionProvider())
    registry.register(FakeWorkflowProvider())
    registry.register(FakeImageGenerationProvider())
    registry.register(FakeImageEditProvider())
    registry.register(FakeVideoProvider())
    registry.register(FakeBlenderProvider())
    return TestClient(create_app(Settings(), registry))


AUTH_HEADERS = {"Authorization": f"Bearer {DEFAULT_API_TOKEN}"}


def test_health_and_models() -> None:
    client = make_client()

    assert client.get("/health").json() == {"status": "ok"}

    response = client.get("/v1/models", headers=AUTH_HEADERS)

    assert response.status_code == 200
    assert response.json()["data"] == [
        {
            "id": "fake-asr",
            "object": "model",
            "modality": "asr",
            "backend": "fake",
            "loaded": True,
            "description": None,
            "defaults": {},
        },
        {
            "id": "fake-tts",
            "object": "model",
            "modality": "tts",
            "backend": "fake",
            "loaded": True,
            "description": None,
            "defaults": {"response_format": "wav"},
        },
    ]


def test_help_page_returns_human_readable_usage_without_auth() -> None:
    client = make_help_client()

    response = client.get("/help")

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/html")
    assert "ServerFactory Help" in response.text
    assert "/v1/help" in response.text
    assert "Authorization: Bearer &lt;token&gt;" in response.text
    assert "fake-video" in response.text
    assert "/v1/videos/generations" in response.text
    assert "fake-image-generation" in response.text
    assert "/v1/images/generations" in response.text
    assert "fake-image-edit" in response.text
    assert "/v1/images/edits" in response.text
    assert "fake-blender" in response.text
    assert "/v1/blender/scripts" in response.text


def test_json_help_requires_auth_and_returns_model_usage() -> None:
    client = make_help_client()

    denied = client.get("/v1/help")
    allowed = client.get("/v1/help", headers=AUTH_HEADERS)

    assert denied.status_code == 401
    assert allowed.status_code == 200
    payload = allowed.json()
    assert payload["object"] == "help"
    assert payload["service"] == "ServerFactory"
    assert payload["transport"]["default_base_url"] == "http://127.0.0.1:8866"
    assert payload["transport"]["auth"] == {
        "type": "bearer",
        "header": "Authorization: Bearer <token>",
        "token_configured": True,
    }
    assert payload["links"]["html_help"] == "/help"
    assert payload["links"]["openapi"] == "/openapi.json"
    model_by_id = {model["id"]: model for model in payload["models"]}
    assert model_by_id["fake-tts"]["usage"]["endpoint"] == "/v1/audio/speech"
    assert model_by_id["fake-tts"]["usage"]["required_parameters"] == ["model", "input"]
    assert model_by_id["fake-video"]["usage"]["endpoint"] == "/v1/videos/generations"
    assert model_by_id["fake-video"]["usage"]["required_parameters"] == [
        "model",
        "positive_prompt",
    ]
    assert model_by_id["fake-video"]["load"] == "/v1/models/fake-video/load"
    assert model_by_id["fake-video"]["load_behavior"] == {
        "scope": "provider_specific",
        "description": "Calls the provider load hook and reports loaded_before/loaded_after.",
    }
    assert (
        "Every registered model has /v1/models/{model}/load; the returned load_scope "
        "explains whether it preloads local weights or starts/checks a remote backend."
        in payload["notes"]
    )
    assert any(endpoint["path"] == "/v1/models/{model}/load" for endpoint in payload["endpoints"])
    assert any(endpoint["path"] == "/v1/models/{model}/unload" for endpoint in payload["endpoints"])
    assert model_by_id["fake-image-edit"]["usage"]["endpoint"] == "/v1/images/edits"
    assert model_by_id["fake-image-edit"]["usage"]["content_type"] == "multipart/form-data"
    assert model_by_id["fake-image-edit"]["usage"]["required_parameters"] == [
        "model",
        "image",
        "prompt",
    ]
    assert any(endpoint["path"] == "/v1/images/edits" for endpoint in payload["endpoints"])
    assert model_by_id["fake-blender"]["usage"]["endpoint"] == "/v1/blender/scripts"
    assert model_by_id["fake-blender"]["usage"]["content_type"] == "multipart/form-data"
    assert model_by_id["fake-blender"]["usage"]["required_parameters"] == [
        "model",
        "script",
    ]
    assert any(endpoint["path"] == "/v1/blender/scripts" for endpoint in payload["endpoints"])


def test_speech_endpoint_returns_wav_bytes() -> None:
    client = make_client()

    response = client.post(
        "/v1/audio/speech",
        json={"model": "fake-tts", "input": "dao", "cfg_value": 1.5},
        headers=AUTH_HEADERS,
    )

    assert response.status_code == 200
    assert response.headers["content-type"] == "audio/wav"
    assert response.content == b"wav:dao:1.5"


def test_speech_endpoint_forwards_indextts2_fields() -> None:
    provider = FakeTTSProvider()
    client = make_tts_client(provider)

    response = client.post(
        "/v1/audio/speech",
        json={
            "model": "fake-tts",
            "input": "dao",
            "prompt_wav": "/tmp/prompt.wav",
            "emo_vector": [0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.9],
            "emo_alpha": 0.7,
            "use_emo_text": True,
            "emo_text": "请开心地说。",
            "max_text_tokens_per_segment": 88,
        },
        headers=AUTH_HEADERS,
    )

    assert response.status_code == 200
    assert provider.calls[0]["prompt_wav"] == "/tmp/prompt.wav"
    assert provider.calls[0]["emo_vector"] == [0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.9]
    assert provider.calls[0]["emo_alpha"] == 0.7
    assert provider.calls[0]["use_emo_text"] is True
    assert provider.calls[0]["emo_text"] == "请开心地说。"
    assert provider.calls[0]["max_text_tokens_per_segment"] == 88


def test_indextts2_multipart_speech_endpoint_uploads_prompt_audio(tmp_path: Path) -> None:
    provider = FakeTTSProvider()
    base_settings = Settings()
    settings = replace(
        base_settings,
        models=replace(
            base_settings.models,
            indextts2=replace(base_settings.models.indextts2, runs_root=tmp_path),
        ),
    )
    client = make_tts_client(provider, settings)

    response = client.post(
        "/v1/audio/speech/indextts2",
        data={
            "model": "fake-tts",
            "input": "新的目标文本。",
            "emotion": "calm",
            "emo_alpha": "0.7",
            "use_emo_text": "true",
            "emo_text": "请开心地说。",
            "delivery": "urgent",
            "intensity": "high",
            "use_random": "true",
            "interval_silence": "180",
            "top_p": "0.9",
            "max_text_tokens_per_segment": "88",
        },
        files={
            "prompt_audio": ("prompt.wav", b"fake-index-prompt-wav", "audio/wav"),
            "emo_audio": ("emo.wav", b"fake-index-emo-wav", "audio/wav"),
        },
        headers=AUTH_HEADERS,
    )

    assert response.status_code == 200
    assert response.headers["content-type"] == "audio/wav"
    call = provider.calls[0]
    assert call["text"] == "新的目标文本。"
    assert call["prompt_wav_bytes"] == b"fake-index-prompt-wav"
    assert call["emo_audio_prompt_bytes"] == b"fake-index-emo-wav"
    assert call["emotion"] == "calm"
    assert call["emo_alpha"] == 0.7
    assert call["use_emo_text"] is True
    assert call["emo_text"] == "请开心地说。"
    assert call["delivery"] == "urgent"
    assert call["intensity"] == "high"
    assert call["use_random"] is True
    assert call["interval_silence"] == 180
    assert call["top_p"] == 0.9
    assert call["max_text_tokens_per_segment"] == 88
    assert response.content == "wav:新的目标文本。:None".encode()


def test_indextts2_multipart_speech_endpoint_accepts_server_prompt_wav(tmp_path: Path) -> None:
    provider = FakeTTSProvider()
    base_settings = Settings()
    settings = replace(
        base_settings,
        models=replace(
            base_settings.models,
            indextts2=replace(base_settings.models.indextts2, runs_root=tmp_path),
        ),
    )
    client = make_tts_client(provider, settings)

    response = client.post(
        "/v1/audio/speech/indextts2",
        data={
            "model": "fake-tts",
            "input": "新的目标文本。",
            "prompt_wav": "/srv/reference.wav",
            "emo_audio_prompt": "/srv/emotion.wav",
        },
        headers=AUTH_HEADERS,
    )

    assert response.status_code == 200
    call = provider.calls[0]
    assert call["prompt_wav"] == "/srv/reference.wav"
    assert call["emo_audio_prompt"] == "/srv/emotion.wav"


def test_indextts2_multipart_speech_endpoint_rejects_missing_speaker_prompt(tmp_path: Path) -> None:
    provider = FakeTTSProvider()
    base_settings = Settings()
    settings = replace(
        base_settings,
        models=replace(
            base_settings.models,
            indextts2=replace(base_settings.models.indextts2, runs_root=tmp_path),
        ),
    )
    client = make_tts_client(provider, settings)

    response = client.post(
        "/v1/audio/speech/indextts2",
        data={"model": "fake-tts", "input": "新的目标文本。"},
        headers=AUTH_HEADERS,
    )

    assert response.status_code == 400
    assert response.json()["error"]["type"] == "invalid_indextts2_request"


def test_voxcpm2_multipart_speech_endpoint_uploads_reference_audio(tmp_path: Path) -> None:
    provider = FakeTTSProvider()
    base_settings = Settings()
    settings = replace(
        base_settings,
        models=replace(
            base_settings.models,
            voxcpm2_tts=replace(base_settings.models.voxcpm2_tts, runs_root=tmp_path),
        ),
    )
    client = make_tts_client(provider, settings)

    response = client.post(
        "/v1/audio/speech/voxcpm2",
        data={
            "model": "fake-tts",
            "input": "新的目标文本。",
            "prompt_text": "参考音频逐字稿。",
            "voice_instruction": "年轻女性，温柔，语速稍慢",
            "cfg_value": "1.7",
            "inference_timesteps": "12",
            "normalize": "true",
            "denoise": "true",
            "min_len": "4",
            "max_len": "512",
            "retry_badcase": "false",
            "retry_badcase_max_times": "2",
            "retry_badcase_ratio_threshold": "4.5",
        },
        files={
            "reference_audio": ("reference.wav", b"fake-reference-wav", "audio/wav"),
            "prompt_audio": ("prompt.wav", b"fake-prompt-wav", "audio/wav"),
        },
        headers=AUTH_HEADERS,
    )

    assert response.status_code == 200
    assert response.headers["content-type"] == "audio/wav"
    call = provider.calls[0]
    assert call["text"] == "新的目标文本。"
    assert call["reference_wav_path_bytes"] == b"fake-reference-wav"
    assert call["prompt_wav_path_bytes"] == b"fake-prompt-wav"
    assert call["prompt_text"] == "参考音频逐字稿。"
    assert call["voice_instruction"] == "年轻女性，温柔，语速稍慢"
    assert call["cfg_value"] == 1.7
    assert call["inference_timesteps"] == 12
    assert call["normalize"] is True
    assert call["denoise"] is True
    assert call["min_len"] == 4
    assert call["max_len"] == 512
    assert call["retry_badcase"] is False
    assert call["retry_badcase_max_times"] == 2
    assert call["retry_badcase_ratio_threshold"] == 4.5
    assert response.content == "wav:新的目标文本。:1.7".encode()


def test_model_health_returns_provider_health() -> None:
    client = make_client()

    response = client.get("/v1/models/fake-tts/health", headers=AUTH_HEADERS)

    assert response.status_code == 200
    assert response.json() == {"model": "fake-tts", "health": {"ok": True}}


def test_model_unload_returns_provider_unload_result() -> None:
    provider = FakeTTSProvider()
    client = make_tts_client(provider)

    response = client.post("/v1/models/fake-tts/unload", headers=AUTH_HEADERS)

    assert response.status_code == 200
    assert provider.unload_calls == 1
    assert response.json() == {
        "model": "fake-tts",
        "unload": {
            "ok": True,
            "backend": "fake",
            "action": "unload",
            "loaded_before": True,
            "loaded_after": False,
        },
    }


def test_model_load_returns_provider_load_result() -> None:
    provider = FakeTTSProvider()
    client = make_tts_client(provider)

    response = client.post("/v1/models/fake-tts/load", headers=AUTH_HEADERS)

    assert response.status_code == 200
    assert provider.load_calls == 1
    assert response.json() == {
        "model": "fake-tts",
        "load": {
            "ok": True,
            "backend": "fake",
            "action": "load",
            "loaded_before": False,
            "loaded_after": True,
        },
    }


def test_all_models_unload_returns_each_provider_result() -> None:
    tts = FakeTTSProvider()
    registry = ModelRegistry()
    registry.register(tts)
    registry.register(FakeASRProvider())
    client = TestClient(create_app(Settings(), registry))

    response = client.post("/v1/models/unload", headers=AUTH_HEADERS)

    assert response.status_code == 200
    assert tts.unload_calls == 1
    assert response.json() == {
        "object": "list",
        "data": [
            {
                "model": "fake-asr",
                "unload": {
                    "ok": True,
                    "backend": "fake",
                    "action": "noop",
                    "loaded_before": True,
                    "loaded_after": True,
                },
            },
            {
                "model": "fake-tts",
                "unload": {
                    "ok": True,
                    "backend": "fake",
                    "action": "unload",
                    "loaded_before": True,
                    "loaded_after": False,
                },
            },
        ],
    }


def test_transcriptions_endpoint_returns_segments() -> None:
    client = make_client()

    response = client.post(
        "/v1/audio/transcriptions",
        data={"model": "fake-asr", "language": "en"},
        files={"file": ("sample.wav", b"fake-audio", "audio/wav")},
        headers=AUTH_HEADERS,
    )

    assert response.status_code == 200
    assert response.json() == {
        "text": "transcribed:en",
        "language": "en",
        "duration": 1.25,
        "segments": [{"id": 1, "start": 0.0, "end": 1.25, "text": "hello"}],
    }


def test_image_segments_endpoint_returns_base64_masks() -> None:
    provider = FakeVisionProvider()
    client = make_vision_client(provider)

    response = client.post(
        "/v1/images/segments",
        data={"model": "fake-vision", "prompt": "doctor", "confidence_threshold": "0.42"},
        files={"file": ("image.png", b"fake-image", "image/png")},
        headers=AUTH_HEADERS,
    )

    assert response.status_code == 200
    assert provider.calls == [
        {
            "image_bytes": b"fake-image",
            "prompt": "doctor",
            "confidence_threshold": 0.42,
        }
    ]
    assert response.json() == {
        "model": "fake-vision",
        "prompt": "doctor",
        "width": 2,
        "height": 2,
        "count": 1,
        "segments": [
            {
                "index": 0,
                "score": 0.875,
                "box": [0.0, 0.0, 1.0, 1.0],
                "mask_png_base64": base64.b64encode(b"fake-mask-png").decode("ascii"),
            }
        ],
    }


def test_comfyui_workflows_endpoint_runs_uploaded_workflow() -> None:
    provider = FakeWorkflowProvider()
    client = make_workflow_client(provider)

    response = client.post(
        "/v1/comfyui/workflows",
        data={
            "model": "fake-workflow",
            "workflow_base_dir": "/tmp/workflows",
            "return_files": "true",
            "timeout": "33",
        },
        files={"workflow": ("workflow.json", b'{"1": {}}', "application/json")},
        headers=AUTH_HEADERS,
    )

    assert response.status_code == 200
    assert provider.calls == [
        {
            "workflow_bytes": b'{"1": {}}',
            "workflow_filename": "workflow.json",
            "workflow_base_dir": "/tmp/workflows",
            "return_files": True,
            "timeout": 33.0,
        }
    ]
    assert response.json() == {
        "model": "fake-workflow",
        "prompt_id": "prompt-1",
        "status": {"status_str": "success"},
        "staged_inputs": [],
        "outputs": [
            {
                "node_id": "22",
                "kind": "images",
                "filename": "ComfyUI_00001_.png",
                "subfolder": "",
                "type": "output",
                "size_bytes": 16,
                "content_base64": "ZmFrZS1pbWFnZS1ieXRlcw==",
            }
        ],
    }


def test_image_generations_endpoint_runs_zimage_provider() -> None:
    provider = FakeImageGenerationProvider()
    client = make_image_generation_client(provider)

    response = client.post(
        "/v1/images/generations",
        data={
            "model": "fake-image-generation",
            "prompt": "quiet mountain shrine at dusk",
            "negative_prompt": "low quality",
            "width": "1024",
            "height": "576",
            "seed": "12345",
            "steps": "12",
            "cfg": "1.5",
            "denoise": "0.9",
            "batch_size": "2",
            "filename_prefix": "serverfactory/zimage/test",
            "return_files": "true",
            "timeout": "33",
        },
        headers=AUTH_HEADERS,
    )

    assert response.status_code == 200
    assert provider.calls == [
        {
            "prompt": "quiet mountain shrine at dusk",
            "negative_prompt": "low quality",
            "width": 1024,
            "height": 576,
            "seed": 12345,
            "steps": 12,
            "cfg": 1.5,
            "denoise": 0.9,
            "batch_size": 2,
            "filename_prefix": "serverfactory/zimage/test",
            "return_files": True,
            "timeout": 33.0,
        }
    ]
    assert response.json() == {
        "model": "fake-image-generation",
        "prompt_id": "prompt-1",
        "status": {"status_str": "success"},
        "parameters": {
            "prompt": "quiet mountain shrine at dusk",
            "negative_prompt": "low quality",
            "width": 1024,
            "height": 576,
            "seed": 12345,
            "steps": 12,
            "cfg": 1.5,
            "denoise": 0.9,
            "batch_size": 2,
            "filename_prefix": "serverfactory/zimage/test",
        },
        "outputs": [
            {
                "node_id": "22",
                "kind": "images",
                "filename": "zimage_00001_.png",
                "subfolder": "",
                "type": "output",
                "size_bytes": 15,
                "content_base64": "ZmFrZS16aW1hZ2UtcG5n",
            }
        ],
    }


def test_image_edits_endpoint_uploads_image_and_runs_provider() -> None:
    provider = FakeImageEditProvider()
    client = make_image_edit_client(provider)

    response = client.post(
        "/v1/images/edits",
        data={
            "model": "fake-image-edit",
            "prompt": "keep composition, make it rainy at night",
            "negative_prompt": "low quality",
            "seed": "12345",
            "steps": "12",
            "cfg": "1.5",
            "denoise": "0.55",
            "megapixels": "1.5",
            "batch_size": "2",
            "filename_prefix": "serverfactory/zimage-i2i/test",
            "return_files": "true",
            "timeout": "33",
        },
        files={"image": ("input.png", b"fake-source-png", "image/png")},
        headers=AUTH_HEADERS,
    )

    assert response.status_code == 200
    assert provider.calls == [
        {
            "image_bytes": b"fake-source-png",
            "image_filename": "input.png",
            "prompt": "keep composition, make it rainy at night",
            "negative_prompt": "low quality",
            "seed": 12345,
            "steps": 12,
            "cfg": 1.5,
            "denoise": 0.55,
            "megapixels": 1.5,
            "batch_size": 2,
            "filename_prefix": "serverfactory/zimage-i2i/test",
            "return_files": True,
            "timeout": 33.0,
        }
    ]
    assert response.json() == {
        "model": "fake-image-edit",
        "prompt_id": "prompt-1",
        "status": {"status_str": "success"},
        "parameters": {
            "prompt": "keep composition, make it rainy at night",
            "negative_prompt": "low quality",
            "seed": 12345,
            "steps": 12,
            "cfg": 1.5,
            "denoise": 0.55,
            "megapixels": 1.5,
            "batch_size": 2,
            "filename_prefix": "serverfactory/zimage-i2i/test",
            "staged_input": "serverfactory/zimage-i2i/uploaded.png",
        },
        "outputs": [
            {
                "node_id": "22",
                "kind": "images",
                "filename": "zimage_i2i_00001_.png",
                "subfolder": "",
                "type": "output",
                "size_bytes": 19,
                "content_base64": "ZmFrZS16aW1hZ2UtaTJp",
            }
        ],
    }


def test_video_generations_endpoint_runs_ltx23_provider() -> None:
    provider = FakeVideoProvider()
    client = make_video_client(provider)

    response = client.post(
        "/v1/videos/generations",
        data={
            "model": "fake-video",
            "positive_prompt": "cinematic shrine video",
            "negative_prompt": "low quality",
            "seconds": "3",
            "frames": "89",
            "fps": "30",
            "width": "960",
            "height": "544",
            "seed": "12345",
            "steps": "10",
            "filename_prefix": "serverfactory/ltx23/test",
            "return_files": "true",
            "timeout": "33",
        },
        headers=AUTH_HEADERS,
    )

    assert response.status_code == 200
    assert provider.calls == [
        {
            "positive_prompt": "cinematic shrine video",
            "negative_prompt": "low quality",
            "seconds": 3,
            "frames": 89,
            "fps": 30.0,
            "width": 960,
            "height": 544,
            "seed": 12345,
            "steps": 10,
            "filename_prefix": "serverfactory/ltx23/test",
            "images": [],
            "return_files": True,
            "timeout": 33.0,
        }
    ]
    assert response.json() == {
        "model": "fake-video",
        "prompt_id": "prompt-1",
        "status": {"status_str": "success"},
        "parameters": {
            "positive_prompt": "cinematic shrine video",
            "negative_prompt": "low quality",
            "seconds": 3,
            "frames": 89,
            "fps": 30.0,
            "width": 960,
            "height": 544,
            "seed": 12345,
            "steps": 10,
            "filename_prefix": "serverfactory/ltx23/test",
        },
        "outputs": [
            {
                "node_id": "161",
                "kind": "gifs",
                "filename": "ltx23_00001.mp4",
                "subfolder": "serverfactory\\ltx23",
                "type": "output",
                "size_bytes": 14,
                "content_base64": "ZmFrZS1sdHgyMy1tcDQ=",
            }
        ],
    }


def test_video_generations_endpoint_uploads_ltx23_images() -> None:
    provider = FakeVideoProvider()
    client = make_video_client(provider)

    response = client.post(
        "/v1/videos/generations",
        data={
            "model": "fake-video",
            "positive_prompt": "cinematic shrine video",
            "frames": "89",
            "image_frames": "0,88",
            "image_strengths": "1.0,0.75",
            "return_files": "false",
        },
        files=[
            ("images", ("start.png", b"fake-start-png", "image/png")),
            ("images", ("end.webp", b"fake-end-webp", "image/webp")),
        ],
        headers=AUTH_HEADERS,
    )

    assert response.status_code == 200
    assert provider.calls[0]["images"] == [
        {
            "image_bytes": b"fake-start-png",
            "image_filename": "start.png",
            "frame": 0,
            "strength": 1.0,
        },
        {
            "image_bytes": b"fake-end-webp",
            "image_filename": "end.webp",
            "frame": 88,
            "strength": 0.75,
        },
    ]
    assert provider.calls[0]["return_files"] is False


def test_blender_scripts_endpoint_runs_uploaded_script() -> None:
    provider = FakeBlenderProvider()
    client = make_blender_client(provider)

    response = client.post(
        "/v1/blender/scripts",
        data={
            "model": "fake-blender",
            "params": '{"camera":"front"}',
            "return_files": "true",
            "timeout": "33",
        },
        files=[
            ("script", ("scene.py", b"import bpy\n", "text/x-python")),
            ("assets", ("texture.png", b"fake-texture", "image/png")),
            ("assets", ("mesh.obj", b"fake-mesh", "text/plain")),
        ],
        headers=AUTH_HEADERS,
    )

    assert response.status_code == 200
    assert provider.calls == [
        {
            "script_bytes": b"import bpy\n",
            "script_filename": "scene.py",
            "assets": [
                {"filename": "texture.png", "content": b"fake-texture"},
                {"filename": "mesh.obj", "content": b"fake-mesh"},
            ],
            "params_json": '{"camera":"front"}',
            "return_files": True,
            "timeout": 33.0,
        }
    ]
    assert response.json() == {
        "model": "fake-blender",
        "run_id": "run-1",
        "status": "success",
        "exit_code": 0,
        "duration_seconds": 1.25,
        "run_dir": "/server/runs/blender/run-1",
        "parameters": {"camera": "front"},
        "outputs": [
            {
                "filename": "render.png",
                "relative_path": "render.png",
                "size_bytes": 15,
                "server_path": "/server/runs/blender/run-1/outputs/render.png",
                "content_base64": "ZmFrZS1yZW5kZXI=",
            }
        ],
        "stdout_tail": "rendered\n",
        "stderr_tail": "",
    }


def test_video_generations_endpoint_preserves_empty_negative_prompt_with_images() -> None:
    provider = FakeVideoProvider()
    client = make_video_client(provider)

    response = client.post(
        "/v1/videos/generations",
        data={
            "model": "fake-video",
            "positive_prompt": "cinematic shrine video",
            "negative_prompt": "",
            "frames": "89",
            "return_files": "false",
        },
        files=[("images", ("start.png", b"fake-start-png", "image/png"))],
        headers=AUTH_HEADERS,
    )

    assert response.status_code == 200
    assert provider.calls[0]["negative_prompt"] == ""


def test_unknown_model_returns_structured_404() -> None:
    client = make_client()

    response = client.post(
        "/v1/audio/speech",
        json={"model": "missing", "input": "dao"},
        headers=AUTH_HEADERS,
    )

    assert response.status_code == 404
    assert response.json() == {
        "error": {"type": "unknown_model", "message": "Unknown model: missing"}
    }


def test_multipart_sent_to_json_speech_endpoint_returns_validation_error() -> None:
    registry = ModelRegistry()
    registry.register(FakeTTSProvider())
    client = TestClient(create_app(Settings(), registry), raise_server_exceptions=False)

    response = client.post(
        "/v1/audio/speech",
        data={
            "model": "fake-tts",
            "input": "dao",
            "use_emo_text": "true",
        },
        files={"prompt_wav": ("prompt.wav", b"\x88\x00\xff\x00fake-audio", "audio/wav")},
        headers=AUTH_HEADERS,
    )

    assert response.status_code == 422
    payload = response.json()
    assert payload["error"]["type"] == "validation_error"
    assert "multipart/form-data" in payload["error"]["message"]


def test_bearer_token_auth_when_configured() -> None:
    client = make_client(replace(Settings(), api_token="secret"))

    denied = client.get("/v1/models")
    allowed = client.get("/v1/models", headers={"Authorization": "Bearer secret"})

    assert denied.status_code == 401
    assert denied.json()["error"]["type"] == "unauthorized"
    assert allowed.status_code == 200
