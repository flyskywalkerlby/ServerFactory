from __future__ import annotations

from dataclasses import asdict
from html import escape
from typing import Any

from serverfactory.config import Settings
from serverfactory.providers.indextts2 import EMOTION_TO_VECTOR
from serverfactory.registry import ModelRegistry


ENDPOINTS = [
    {"method": "GET", "path": "/health", "auth_required": False, "description": "Basic service health check."},
    {"method": "GET", "path": "/help", "auth_required": False, "description": "Human-readable help page."},
    {"method": "GET", "path": "/v1/help", "auth_required": True, "description": "Machine-readable help payload."},
    {"method": "GET", "path": "/v1/models", "auth_required": True, "description": "List registered models."},
    {"method": "GET", "path": "/v1/models/{model}/health", "auth_required": True, "description": "Inspect model paths and loaded state."},
    {"method": "POST", "path": "/v1/models/{model}/load", "auth_required": True, "description": "Load or preflight the model provider before the first real task."},
    {"method": "POST", "path": "/v1/models/{model}/unload", "auth_required": True, "description": "Unload a model or free the shared ComfyUI cache."},
    {"method": "POST", "path": "/v1/models/unload", "auth_required": True, "description": "Unload every registered model."},
    {"method": "POST", "path": "/v1/audio/speech", "auth_required": True, "description": "Text-to-speech."},
    {"method": "POST", "path": "/v1/audio/speech/voxcpm2", "auth_required": True, "description": "VoxCPM2 TTS with uploaded reference or prompt audio."},
    {"method": "POST", "path": "/v1/audio/speech/indextts2", "auth_required": True, "description": "IndexTTS2 TTS with uploaded prompt audio."},
    {"method": "POST", "path": "/v1/audio/transcriptions", "auth_required": True, "description": "Speech-to-text transcription."},
    {"method": "POST", "path": "/v1/images/segments", "auth_required": True, "description": "Text-prompted image segmentation."},
    {"method": "POST", "path": "/v1/images/generations", "auth_required": True, "description": "Image generation."},
    {"method": "POST", "path": "/v1/images/edits", "auth_required": True, "description": "Image-to-image editing with multipart image upload."},
    {"method": "POST", "path": "/v1/videos/generations", "auth_required": True, "description": "Video generation."},
    {"method": "POST", "path": "/v1/blender/scripts", "auth_required": True, "description": "Run an uploaded Blender Python script and return output files."},
    {"method": "POST", "path": "/v1/comfyui/workflows", "auth_required": True, "description": "Run a ComfyUI API workflow JSON."},
]


USAGE_BY_MODALITY = {
    "tts": {
        "endpoint": "/v1/audio/speech",
        "method": "POST",
        "content_type": "application/json",
        "required_parameters": ["model", "input"],
        "optional_parameters": [
            "response_format",
            "voice",
            "reference_audio",
            "prompt_audio",
            "prompt_text",
            "voice_instruction",
            "cfg_value",
            "inference_timesteps",
            "normalize",
            "denoise",
            "min_len",
            "max_len",
            "retry_badcase",
            "retry_badcase_max_times",
            "retry_badcase_ratio_threshold",
            "prompt_wav",
            "emo_vector",
            "emo_alpha",
            "use_emo_text",
            "emo_text",
            "max_text_tokens_per_segment",
        ],
        "returns": "audio/wav bytes",
    },
    "asr": {
        "endpoint": "/v1/audio/transcriptions",
        "method": "POST",
        "content_type": "multipart/form-data",
        "required_parameters": ["model", "file"],
        "optional_parameters": ["language", "beam_size"],
        "returns": "JSON transcription text and segments",
    },
    "vision": {
        "endpoint": "/v1/images/segments",
        "method": "POST",
        "content_type": "multipart/form-data",
        "required_parameters": ["model", "file", "prompt"],
        "optional_parameters": ["confidence_threshold"],
        "returns": "JSON boxes, scores, and mask_png_base64 fields",
    },
    "image-generation": {
        "endpoint": "/v1/images/generations",
        "method": "POST",
        "content_type": "application/x-www-form-urlencoded or multipart/form-data",
        "required_parameters": ["model", "prompt"],
        "optional_parameters": [
            "negative_prompt",
            "width",
            "height",
            "seed",
            "steps",
            "cfg",
            "denoise",
            "batch_size",
            "filename_prefix",
            "return_files",
            "timeout",
        ],
        "returns": "JSON image metadata and optional content_base64 files",
    },
    "image-edit": {
        "endpoint": "/v1/images/edits",
        "method": "POST",
        "content_type": "multipart/form-data",
        "required_parameters": ["model", "image", "prompt"],
        "optional_parameters": [
            "negative_prompt",
            "seed",
            "steps",
            "cfg",
            "denoise",
            "megapixels",
            "batch_size",
            "filename_prefix",
            "return_files",
            "timeout",
        ],
        "returns": "JSON image metadata and optional content_base64 files",
    },
    "video": {
        "endpoint": "/v1/videos/generations",
        "method": "POST",
        "content_type": "application/x-www-form-urlencoded or multipart/form-data",
        "required_parameters": ["model", "positive_prompt"],
        "optional_parameters": [
            "negative_prompt",
            "seconds",
            "frames",
            "fps",
            "width",
            "height",
            "seed",
            "steps",
            "images",
            "image_frames",
            "image_strengths",
            "filename_prefix",
            "return_files",
            "timeout",
        ],
        "returns": "JSON video metadata and optional content_base64 files",
    },
    "workflow": {
        "endpoint": "/v1/comfyui/workflows",
        "method": "POST",
        "content_type": "multipart/form-data",
        "required_parameters": ["model", "workflow"],
        "optional_parameters": ["workflow_base_dir", "return_files", "timeout"],
        "returns": "JSON workflow outputs and optional content_base64 files",
    },
    "blender": {
        "endpoint": "/v1/blender/scripts",
        "method": "POST",
        "content_type": "multipart/form-data",
        "required_parameters": ["model", "script"],
        "optional_parameters": ["assets", "params", "return_files", "timeout"],
        "returns": "JSON run metadata and optional content_base64 files",
    },
}


CLIENTS = {
    "voxcpm2-tts": {
        "path": "clients/voxcpm2-tts.py",
        "command": (
            "python clients/voxcpm2-tts.py --base-url {base_url} --text 'text' "
            "--reference-audio speaker.wav --voice-instruction 'young gentle voice' --output tts.wav"
        ),
    },
    "indextts2": {
        "path": "clients/indextts2.py",
        "command": (
            "python clients/indextts2.py --base-url {base_url} --text 'text' "
            "--prompt-audio reference.wav --output indextts2.wav"
        ),
    },
    "faster-whisper-large-v3": {
        "path": None,
        "command": (
            "curl -X POST {base_url}/v1/audio/transcriptions "
            "-H 'Authorization: Bearer <token>' -F model=faster-whisper-large-v3 "
            "-F language=zh -F file=@sample.wav"
        ),
    },
    "sam3-image": {
        "path": "clients/sam3-image.py",
        "command": (
            "python clients/sam3-image.py --base-url {base_url} "
            "--image input.png --prompt 'person on the right' --output-dir sam3-masks"
        ),
    },
    "zimage-t2i": {
        "path": "clients/zimage-t2i.py",
        "command": (
            "python clients/zimage-t2i.py --base-url {base_url} "
            "--prompt 'quiet mountain shrine at dusk' --output-dir zimage-outputs"
        ),
    },
    "zimage-i2i": {
        "path": "clients/zimage-i2i.py",
        "command": (
            "python clients/zimage-i2i.py --base-url {base_url} "
            "--image input.png --prompt 'keep composition, make it rainy at night' "
            "--denoise 0.45 --output-dir zimage-i2i-outputs"
        ),
    },
    "flux2-klein": {
        "path": "clients/flux2-klein.py",
        "command": (
            "python clients/flux2-klein.py --base-url {base_url} "
            "--image input.png --prompt 'keep subject, change background to rainy night' "
            "--megapixels 1.0 --output-dir flux2-klein-outputs"
        ),
    },
    "ltx23-video": {
        "path": "clients/ltx23-video.py",
        "command": (
            "python clients/ltx23-video.py --base-url {base_url} "
            "--prompt 'cinematic shrine video' --seconds 3 --fps 30 --output-dir ltx23-outputs"
        ),
    },
    "blender-python": {
        "path": "clients/blender-python.py",
        "command": (
            "python clients/blender-python.py --base-url {base_url} "
            "--script scene.py --asset texture.png --output-dir blender-outputs"
        ),
    },
    "comfyui-workflow": {
        "path": "clients/comfyui-workflow.py",
        "command": (
            "python clients/comfyui-workflow.py --base-url {base_url} "
            "--workflow workflow_api.json --output-dir comfyui-outputs"
        ),
    },
}


def build_help_payload(
    settings: Settings,
    registry: ModelRegistry,
    *,
    request_base_url: str | None = None,
) -> dict[str, Any]:
    base_url = _default_base_url(settings)
    return {
        "object": "help",
        "service": "ServerFactory",
        "transport": {
            "default_base_url": base_url,
            "request_base_url": request_base_url,
            "auth": {
                "type": "bearer",
                "header": "Authorization: Bearer <token>",
                "token_configured": settings.api_token is not None,
            },
        },
        "links": {
            "html_help": "/help",
            "json_help": "/v1/help",
            "models": "/v1/models",
            "openapi": "/openapi.json",
            "swagger_ui": "/docs",
            "redoc": "/redoc",
        },
        "endpoints": ENDPOINTS,
        "models": [
            _model_help_payload(model, base_url=base_url)
            for model in registry.list_models()
        ],
        "notes": [
            "All /v1 routes require bearer-token auth.",
            "ComfyUI-backed model servers use the fixed ComfyUI backend configured in ServerFactory.",
            (
                "Every registered model has /v1/models/{model}/load; the returned load_scope "
                "explains whether it preloads local weights or starts/checks a remote backend."
            ),
            "Use /v1/models/{model}/unload or /v1/models/unload to release loaded model memory.",
            (
                "Local providers preload weights on load; ComfyUI providers start or "
                "check the shared backend and load weights when a workflow runs."
            ),
        ],
    }


def render_help_html(payload: dict[str, Any]) -> str:
    auth_header = payload["transport"]["auth"]["header"]
    base_url = payload["transport"]["default_base_url"]
    endpoint_rows = "\n".join(
        "<tr>"
        f"<td>{escape(endpoint['method'])}</td>"
        f"<td><code>{escape(endpoint['path'])}</code></td>"
        f"<td>{'yes' if endpoint['auth_required'] else 'no'}</td>"
        f"<td>{escape(endpoint['description'])}</td>"
        "</tr>"
        for endpoint in payload["endpoints"]
    )
    model_rows = "\n".join(_model_html(model) for model in payload["models"])
    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>ServerFactory Help</title>
  <style>
    body {{ font-family: system-ui, sans-serif; margin: 32px; line-height: 1.45; color: #171717; }}
    code, pre {{ background: #f4f4f5; border-radius: 4px; padding: 2px 4px; }}
    pre {{ padding: 12px; overflow-x: auto; }}
    table {{ border-collapse: collapse; width: 100%; margin: 12px 0 28px; }}
    th, td {{ border: 1px solid #d4d4d8; padding: 8px; vertical-align: top; text-align: left; }}
    th {{ background: #f4f4f5; }}
    section {{ margin-top: 28px; }}
  </style>
</head>
<body>
  <h1>ServerFactory Help</h1>
  <p>Base URL: <code>{escape(str(base_url))}</code></p>
  <p>Auth header for /v1 routes: <code>{escape(str(auth_header))}</code></p>
  <p>Machine-readable help: <code>/v1/help</code>. OpenAPI: <code>/openapi.json</code>. Swagger UI: <code>/docs</code>.</p>

  <section>
    <h2>Endpoints</h2>
    <table>
      <thead><tr><th>Method</th><th>Path</th><th>Auth</th><th>Description</th></tr></thead>
      <tbody>{endpoint_rows}</tbody>
    </table>
  </section>

  <section>
    <h2>Models</h2>
    {model_rows}
  </section>
</body>
</html>"""


def _model_help_payload(model: Any, *, base_url: str) -> dict[str, Any]:
    payload = asdict(model)
    usage = dict(USAGE_BY_MODALITY.get(model.modality, {}))
    usage["model"] = model.id
    if model.id == "voxcpm2-tts":
        usage["endpoint"] = "/v1/audio/speech/voxcpm2"
        usage["content_type"] = "multipart/form-data"
        usage["enhanced_endpoint"] = {
            "endpoint": "/v1/audio/speech/voxcpm2",
            "method": "POST",
            "content_type": "multipart/form-data",
            "required_parameters": ["model", "input"],
            "file_parameters": ["reference_audio", "prompt_audio"],
            "optional_parameters": [
                "prompt_text",
                "voice_instruction",
                "response_format",
                "cfg_value",
                "inference_timesteps",
                "normalize",
                "denoise",
                "min_len",
                "max_len",
                "retry_badcase",
                "retry_badcase_max_times",
                "retry_badcase_ratio_threshold",
            ],
            "notes": [
                "Use this endpoint when uploading reference or prompt audio.",
                "Upload audio bytes as multipart files; do not send downstream local paths.",
                "Uploaded audio is archived under /home/lby/GitHub/ServerFactory/runs/voxcpm2/<run_id>/inputs/.",
                "voice_instruction is automatically wrapped with ASCII parentheses before synthesis.",
            ],
        }
    if model.id == "indextts2":
        usage["endpoint"] = "/v1/audio/speech/indextts2"
        usage["content_type"] = "multipart/form-data"
        usage["required_parameters"] = ["model", "input"]
        usage["speaker_prompt_parameters"] = ["prompt_audio", "prompt_wav"]
        usage["emotion_presets"] = sorted(EMOTION_TO_VECTOR)
        usage["optional_parameters"] = [
            "response_format",
            "prompt_wav",
            "emo_audio_prompt",
            "emotion",
            "delivery",
            "intensity",
            "emo_vector",
            "emo_alpha",
            "emo_audio",
            "use_emo_text",
            "emo_text",
            "use_random",
            "interval_silence",
            "max_text_tokens_per_segment",
            "do_sample",
            "top_p",
            "top_k",
            "temperature",
            "length_penalty",
            "num_beams",
            "repetition_penalty",
            "max_mel_tokens",
        ]
        usage["enhanced_endpoint"] = {
            "endpoint": "/v1/audio/speech/indextts2",
            "method": "POST",
            "content_type": "multipart/form-data",
            "required_parameters": ["model", "input"],
            "speaker_prompt_parameters": ["prompt_audio", "prompt_wav"],
            "file_parameters": ["prompt_audio", "emo_audio"],
            "emotion_presets": sorted(EMOTION_TO_VECTOR),
            "optional_parameters": [
                "response_format",
                "prompt_wav",
                "emo_audio_prompt",
                "emotion",
                "delivery",
                "intensity",
                "emo_vector",
                "emo_alpha",
                "emo_audio",
                "use_emo_text",
                "emo_text",
                "use_random",
                "interval_silence",
                "max_text_tokens_per_segment",
                "do_sample",
                "top_p",
                "top_k",
                "temperature",
                "length_penalty",
                "num_beams",
                "repetition_penalty",
                "max_mel_tokens",
            ],
            "notes": [
                "IndexTTS2 requires exactly one speaker prompt source: prompt_audio upload or prompt_wav server path.",
                "Use prompt_audio for downstream machines; prompt_wav is only for files already visible to the server.",
                "emo_audio upload and emo_audio_prompt server path are optional emotion reference sources.",
                "emotion accepts the built-in presets: happy, angry, sad, fear, disgust, melancholy, surprise, calm.",
                "delivery/intensity follow the existing NovelToAnime mapping and can build emo_text/emo_alpha automatically.",
                "Upload audio bytes as multipart files; do not send downstream local paths.",
                "Uploaded audio is archived under /home/lby/GitHub/ServerFactory/runs/indextts2/<run_id>/inputs/.",
                "Legacy /v1/audio/speech JSON still accepts prompt_wav only when the file already exists on the server.",
            ],
        }
    if usage.get("endpoint"):
        usage["curl_example"] = _curl_example(model.id, usage)
    client = CLIENTS.get(model.id)
    if client is not None:
        usage["client"] = {
            "path": client["path"],
            "command": client["command"].format(base_url=base_url),
        }
    return {
        "id": payload["id"],
        "modality": payload["modality"],
        "backend": payload["backend"],
        "loaded": payload["loaded"],
        "description": payload["description"],
        "defaults": payload["defaults"],
        "load_behavior": _load_behavior(model),
        "health": f"/v1/models/{model.id}/health",
        "load": f"/v1/models/{model.id}/load",
        "unload": f"/v1/models/{model.id}/unload",
        "usage": usage,
    }


def _model_html(model: dict[str, Any]) -> str:
    usage = model["usage"]
    client = usage.get("client") or {}
    optional = ", ".join(usage.get("optional_parameters") or [])
    required = ", ".join(usage.get("required_parameters") or [])
    enhanced = usage.get("enhanced_endpoint") or {}
    load_behavior = model["load_behavior"]
    client_line = ""
    if client.get("path") or client.get("command"):
        client_line = (
            f"<p>Client: <code>{escape(str(client.get('path') or 'curl'))}</code></p>"
            f"<pre>{escape(str(client.get('command') or ''))}</pre>"
        )
    enhanced_line = ""
    if enhanced:
        files = ", ".join(enhanced.get("file_parameters") or [])
        enhanced_line = (
            f"<p>Enhanced endpoint: <code>{escape(enhanced.get('method', ''))} "
            f"{escape(enhanced.get('endpoint', ''))}</code>; "
            f"content type: <code>{escape(enhanced.get('content_type', ''))}</code>; "
            f"files: <code>{escape(files)}</code></p>"
        )
    return f"""
    <article>
      <h3><code>{escape(model['id'])}</code></h3>
      <p>{escape(str(model.get('description') or 'No description.'))}</p>
      <p>Modality: <code>{escape(model['modality'])}</code>; backend: <code>{escape(model['backend'])}</code>; loaded: <code>{escape(str(model['loaded']).lower())}</code></p>
      <p>Endpoint: <code>{escape(usage.get('method', ''))} {escape(usage.get('endpoint', ''))}</code></p>
      {enhanced_line}
      <p>Required: <code>{escape(required)}</code></p>
      <p>Optional: <code>{escape(optional)}</code></p>
      <p>Load behavior: <code>{escape(load_behavior['scope'])}</code>; {escape(load_behavior['description'])}</p>
      <p>Health: <code>{escape(model['health'])}</code>; load: <code>{escape(model['load'])}</code>; unload: <code>{escape(model['unload'])}</code></p>
      {client_line}
    </article>
    """


def _load_behavior(model: Any) -> dict[str, str]:
    if model.id == "indextts2":
        return {
            "scope": "worker",
            "description": "Starts the persistent IndexTTS2 worker and keeps the model loaded between speech requests.",
        }
    if model.backend in {"voxcpm", "faster-whisper", "sam3"}:
        return {
            "scope": "model",
            "description": "Loads local model weights into the ServerFactory process before the first task.",
        }
    if model.backend.startswith("comfyui"):
        return {
            "scope": "comfyui_backend",
            "description": "Starts or checks the fixed ComfyUI backend; model weights are loaded by ComfyUI when the workflow runs.",
        }
    if model.backend == "blender-subprocess":
        return {
            "scope": "runtime_check",
            "description": "Checks the Blender executable; Blender starts per request and exits when the script finishes.",
        }
    return {
        "scope": "provider_specific",
        "description": "Calls the provider load hook and reports loaded_before/loaded_after.",
    }


def _curl_example(model_id: str, usage: dict[str, Any]) -> str:
    endpoint = usage["endpoint"]
    content_type = usage.get("content_type", "")
    if content_type == "application/json":
        return (
            f"curl -X POST {endpoint} -H 'Authorization: Bearer <token>' "
            f"-H 'Content-Type: application/json' -d '{{\"model\":\"{model_id}\"}}'"
        )
    if endpoint == "/v1/images/edits":
        return (
            f"curl -X POST {endpoint} -H 'Authorization: Bearer <token>' "
            f"-F model={model_id} -F image=@input.png -F prompt='edit instruction'"
        )
    if endpoint == "/v1/audio/speech/indextts2":
        return (
            f"curl -X POST {endpoint} -H 'Authorization: Bearer <token>' "
            f"-F model={model_id} -F input='text to synthesize' "
            f"-F prompt_audio=@reference.wav -F emotion=calm"
        )
    if endpoint == "/v1/audio/speech/voxcpm2":
        return (
            f"curl -X POST {endpoint} -H 'Authorization: Bearer <token>' "
            f"-F model={model_id} -F input='text to synthesize' "
            f"-F reference_audio=@reference.wav"
        )
    if endpoint == "/v1/videos/generations":
        return (
            f"curl -X POST {endpoint} -H 'Authorization: Bearer <token>' "
            f"-F model={model_id} -F positive_prompt='video prompt' "
            f"-F images=@start.png -F image_frames=0 -F image_strengths=1.0"
        )
    if endpoint == "/v1/blender/scripts":
        return (
            f"curl -X POST {endpoint} -H 'Authorization: Bearer <token>' "
            f"-F model={model_id} -F script=@scene.py -F params='{{\"camera\":\"front\"}}'"
        )
    return (
        f"curl -X POST {endpoint} -H 'Authorization: Bearer <token>' "
        f"-F model={model_id}"
    )


def _default_base_url(settings: Settings) -> str:
    host = "127.0.0.1" if settings.host == "0.0.0.0" else settings.host
    return f"http://{host}:{settings.port}"
