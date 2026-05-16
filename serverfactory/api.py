from __future__ import annotations

import base64
import os
import tempfile
from dataclasses import asdict
from pathlib import Path
from typing import Annotated, Any

from fastapi import Depends, FastAPI, File, Form, Header, Request, UploadFile
from fastapi.responses import HTMLResponse, JSONResponse, Response
from pydantic import BaseModel, Field

from serverfactory.auth import UnauthorizedError, check_bearer_token
from serverfactory.config import Settings
from serverfactory.help import build_help_payload, render_help_html
from serverfactory.providers.base import ModelMetadata, ProviderBase
from serverfactory.registry import ModelRegistry, UnknownModelError


class SpeechRequest(BaseModel):
    model: str
    input: str = Field(min_length=1)
    voice: str | None = None
    response_format: str = "wav"
    cfg_value: float | None = None
    inference_timesteps: int | None = None
    prompt_wav: str | None = None
    emo_vector: list[float] | None = None
    emo_alpha: float | None = None
    use_emo_text: bool | None = None
    emo_text: str | None = None
    max_text_tokens_per_segment: int | None = None


class APIError(Exception):
    def __init__(self, status_code: int, error_type: str, message: str) -> None:
        self.status_code = status_code
        self.error_type = error_type
        self.message = message


def create_app(settings: Settings, registry: ModelRegistry) -> FastAPI:
    app = FastAPI(title="ServerFactory")

    async def require_auth(authorization: Annotated[str | None, Header()] = None) -> None:
        check_bearer_token(settings, authorization)

    @app.exception_handler(APIError)
    async def handle_api_error(_: object, exc: APIError) -> JSONResponse:
        return _error_response(exc.status_code, exc.error_type, exc.message)

    @app.exception_handler(UnknownModelError)
    async def handle_unknown_model(_: object, exc: UnknownModelError) -> JSONResponse:
        return _error_response(404, "unknown_model", f"Unknown model: {exc.model_id}")

    @app.exception_handler(UnauthorizedError)
    async def handle_unauthorized(_: object, exc: UnauthorizedError) -> JSONResponse:
        return _error_response(401, "unauthorized", str(exc))

    @app.get("/health")
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/help", response_class=HTMLResponse)
    async def help_page(request: Request) -> HTMLResponse:
        payload = build_help_payload(
            settings,
            registry,
            request_base_url=str(request.base_url).rstrip("/"),
        )
        return HTMLResponse(render_help_html(payload))

    @app.get("/v1/help", dependencies=[Depends(require_auth)])
    async def json_help(request: Request) -> dict[str, object]:
        return build_help_payload(
            settings,
            registry,
            request_base_url=str(request.base_url).rstrip("/"),
        )

    @app.get("/v1/models", dependencies=[Depends(require_auth)])
    async def list_models() -> dict[str, object]:
        return {
            "object": "list",
            "data": [_model_payload(model) for model in registry.list_models()],
        }

    @app.get("/v1/models/{model_id}/health", dependencies=[Depends(require_auth)])
    async def model_health(model_id: str) -> dict[str, object]:
        provider = registry.get(model_id)
        return {"model": model_id, "health": provider.health()}

    @app.post("/v1/models/unload", dependencies=[Depends(require_auth)])
    async def unload_all_models() -> dict[str, object]:
        return {
            "object": "list",
            "data": [
                {"model": model.id, "unload": registry.get(model.id).unload()}
                for model in registry.list_models()
            ],
        }

    @app.post("/v1/models/{model_id}/load", dependencies=[Depends(require_auth)])
    async def load_model(model_id: str) -> dict[str, object]:
        provider = registry.get(model_id)
        try:
            payload = provider.load()
        except ValueError as exc:
            raise APIError(400, "invalid_model_load", str(exc)) from exc
        except TimeoutError as exc:
            raise APIError(504, "model_load_timeout", str(exc)) from exc
        except RuntimeError as exc:
            raise APIError(500, "model_load_failed", str(exc)) from exc
        return {"model": model_id, "load": payload}

    @app.post("/v1/models/{model_id}/unload", dependencies=[Depends(require_auth)])
    async def unload_model(model_id: str) -> dict[str, object]:
        provider = registry.get(model_id)
        return {"model": model_id, "unload": provider.unload()}

    @app.post("/v1/audio/speech", dependencies=[Depends(require_auth)])
    async def speech(request: SpeechRequest) -> Response:
        provider = _provider_for(registry, request.model, "tts")
        synthesize = getattr(provider, "synthesize", None)
        if synthesize is None:
            raise APIError(400, "unsupported_model", f"Model '{request.model}' does not support TTS.")

        audio, media_type = synthesize(
            request.input,
            voice=request.voice,
            response_format=request.response_format,
            cfg_value=request.cfg_value,
            inference_timesteps=request.inference_timesteps,
            prompt_wav=request.prompt_wav,
            emo_vector=request.emo_vector,
            emo_alpha=request.emo_alpha,
            use_emo_text=request.use_emo_text,
            emo_text=request.emo_text,
            max_text_tokens_per_segment=request.max_text_tokens_per_segment,
        )
        return Response(content=audio, media_type=media_type)

    @app.post("/v1/audio/transcriptions", dependencies=[Depends(require_auth)])
    async def transcriptions(
        file: Annotated[UploadFile, File()],
        model: Annotated[str, Form()],
        language: Annotated[str | None, Form()] = None,
        beam_size: Annotated[int | None, Form()] = None,
    ) -> JSONResponse:
        provider = _provider_for(registry, model, "asr")
        transcribe = getattr(provider, "transcribe", None)
        if transcribe is None:
            raise APIError(400, "unsupported_model", f"Model '{model}' does not support ASR.")

        suffix = Path(file.filename or "audio").suffix
        temp_path = _write_upload_to_temp(await file.read(), suffix)
        try:
            payload = transcribe(str(temp_path), language=language, beam_size=beam_size)
        finally:
            temp_path.unlink(missing_ok=True)
        return JSONResponse(payload)

    @app.post("/v1/images/segments", dependencies=[Depends(require_auth)])
    async def image_segments(
        file: Annotated[UploadFile, File()],
        model: Annotated[str, Form()],
        prompt: Annotated[str, Form()],
        confidence_threshold: Annotated[float | None, Form()] = None,
    ) -> JSONResponse:
        provider = _provider_for(registry, model, "vision")
        segment_image = getattr(provider, "segment_image", None)
        if segment_image is None:
            raise APIError(
                400,
                "unsupported_model",
                f"Model '{model}' does not support image segmentation.",
            )

        payload = segment_image(
            await file.read(),
            prompt=prompt,
            confidence_threshold=confidence_threshold,
        )
        return JSONResponse(_image_segments_payload(model, prompt, payload))

    @app.post("/v1/images/generations", dependencies=[Depends(require_auth)])
    async def image_generations(
        model: Annotated[str, Form()],
        prompt: Annotated[str, Form()],
        negative_prompt: Annotated[str | None, Form()] = None,
        width: Annotated[int | None, Form()] = None,
        height: Annotated[int | None, Form()] = None,
        seed: Annotated[int | None, Form()] = None,
        steps: Annotated[int | None, Form()] = None,
        cfg: Annotated[float | None, Form()] = None,
        denoise: Annotated[float | None, Form()] = None,
        batch_size: Annotated[int | None, Form()] = None,
        filename_prefix: Annotated[str | None, Form()] = None,
        return_files: Annotated[bool, Form()] = True,
        timeout: Annotated[float | None, Form()] = None,
    ) -> JSONResponse:
        provider = _provider_for(registry, model, "image-generation")
        generate_image = getattr(provider, "generate_image", None)
        if generate_image is None:
            raise APIError(
                400,
                "unsupported_model",
                f"Model '{model}' does not support image generation.",
            )

        payload = generate_image(
            prompt=prompt,
            negative_prompt=negative_prompt,
            width=width,
            height=height,
            seed=seed,
            steps=steps,
            cfg=cfg,
            denoise=denoise,
            batch_size=batch_size,
            filename_prefix=filename_prefix,
            return_files=return_files,
            timeout=timeout,
        )
        return JSONResponse({"model": model, **payload})

    @app.post("/v1/images/edits", dependencies=[Depends(require_auth)])
    async def image_edits(
        image: Annotated[UploadFile, File()],
        model: Annotated[str, Form()],
        prompt: Annotated[str, Form()],
        negative_prompt: Annotated[str | None, Form()] = None,
        seed: Annotated[int | None, Form()] = None,
        steps: Annotated[int | None, Form()] = None,
        cfg: Annotated[float | None, Form()] = None,
        denoise: Annotated[float | None, Form()] = None,
        filename_prefix: Annotated[str | None, Form()] = None,
        return_files: Annotated[bool, Form()] = True,
        timeout: Annotated[float | None, Form()] = None,
    ) -> JSONResponse:
        provider = _provider_for(registry, model, "image-edit")
        edit_image = getattr(provider, "edit_image", None)
        if edit_image is None:
            raise APIError(
                400,
                "unsupported_model",
                f"Model '{model}' does not support image editing.",
            )

        try:
            payload = edit_image(
                image_bytes=await image.read(),
                image_filename=image.filename,
                prompt=prompt,
                negative_prompt=negative_prompt,
                seed=seed,
                steps=steps,
                cfg=cfg,
                denoise=denoise,
                filename_prefix=filename_prefix,
                return_files=return_files,
                timeout=timeout,
            )
        except ValueError as exc:
            raise APIError(400, "invalid_image_edit_request", str(exc)) from exc
        except TimeoutError as exc:
            raise APIError(504, "image_edit_timeout", str(exc)) from exc

        return JSONResponse({"model": model, **payload})

    @app.post("/v1/videos/generations", dependencies=[Depends(require_auth)])
    async def video_generations(
        model: Annotated[str, Form()],
        positive_prompt: Annotated[str, Form()],
        images: Annotated[list[UploadFile] | None, File()] = None,
        negative_prompt: Annotated[str | None, Form()] = None,
        seconds: Annotated[int | None, Form()] = None,
        frames: Annotated[int | None, Form()] = None,
        fps: Annotated[float | None, Form()] = None,
        width: Annotated[int | None, Form()] = None,
        height: Annotated[int | None, Form()] = None,
        seed: Annotated[int | None, Form()] = None,
        steps: Annotated[int | None, Form()] = None,
        image_frames: Annotated[str | None, Form()] = None,
        image_strengths: Annotated[str | None, Form()] = None,
        filename_prefix: Annotated[str | None, Form()] = None,
        return_files: Annotated[bool, Form()] = True,
        timeout: Annotated[float | None, Form()] = None,
    ) -> JSONResponse:
        provider = _provider_for(registry, model, "video")
        generate_video = getattr(provider, "generate_video", None)
        if generate_video is None:
            raise APIError(
                400,
                "unsupported_model",
                f"Model '{model}' does not support video generation.",
            )

        try:
            image_inputs = await _video_image_inputs(images, image_frames, image_strengths)
            payload = generate_video(
                positive_prompt=positive_prompt,
                negative_prompt=negative_prompt,
                seconds=seconds,
                frames=frames,
                fps=fps,
                width=width,
                height=height,
                seed=seed,
                steps=steps,
                filename_prefix=filename_prefix,
                images=image_inputs,
                return_files=return_files,
                timeout=timeout,
            )
        except ValueError as exc:
            raise APIError(400, "invalid_video_request", str(exc)) from exc
        except TimeoutError as exc:
            raise APIError(504, "video_generation_timeout", str(exc)) from exc

        return JSONResponse({"model": model, **payload})

    @app.post("/v1/comfyui/workflows", dependencies=[Depends(require_auth)])
    async def comfyui_workflows(
        workflow: Annotated[UploadFile, File()],
        model: Annotated[str, Form()],
        workflow_base_dir: Annotated[str | None, Form()] = None,
        return_files: Annotated[bool, Form()] = True,
        timeout: Annotated[float | None, Form()] = None,
    ) -> JSONResponse:
        provider = _provider_for(registry, model, "workflow")
        run_workflow = getattr(provider, "run_workflow", None)
        if run_workflow is None:
            raise APIError(
                400,
                "unsupported_model",
                f"Model '{model}' does not support ComfyUI workflows.",
            )

        try:
            payload = run_workflow(
                await workflow.read(),
                workflow_filename=workflow.filename,
                workflow_base_dir=workflow_base_dir,
                return_files=return_files,
                timeout=timeout,
            )
        except (TypeError, ValueError) as exc:
            raise APIError(400, "invalid_workflow", str(exc)) from exc
        except FileNotFoundError as exc:
            raise APIError(400, "missing_workflow_input", str(exc)) from exc
        except TimeoutError as exc:
            raise APIError(504, "workflow_timeout", str(exc)) from exc

        return JSONResponse({"model": model, **payload})

    return app


def _provider_for(registry: ModelRegistry, model_id: str, modality: str) -> ProviderBase:
    provider = registry.get(model_id)
    if provider.metadata.modality != modality:
        raise APIError(
            400,
            "wrong_modality",
            f"Model '{model_id}' has modality '{provider.metadata.modality}', not '{modality}'.",
        )
    return provider


def _model_payload(metadata: ModelMetadata) -> dict[str, Any]:
    payload = asdict(metadata)
    payload["object"] = "model"
    return {
        "id": payload["id"],
        "object": payload["object"],
        "modality": payload["modality"],
        "backend": payload["backend"],
        "loaded": payload["loaded"],
        "description": payload["description"],
        "defaults": payload["defaults"],
    }


def _error_response(status_code: int, error_type: str, message: str) -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content={"error": {"type": error_type, "message": message}},
    )


def _image_segments_payload(model: str, prompt: str, payload: dict[str, object]) -> dict[str, object]:
    segments = []
    for segment in payload["segments"]:
        item = dict(segment)
        mask_png = item.pop("mask_png")
        item["mask_png_base64"] = base64.b64encode(mask_png).decode("ascii")
        segments.append(item)
    return {
        "model": model,
        "prompt": prompt,
        "width": payload["width"],
        "height": payload["height"],
        "count": payload["count"],
        "segments": segments,
    }


async def _video_image_inputs(
    images: list[UploadFile] | None,
    image_frames: str | None,
    image_strengths: str | None,
) -> list[dict[str, object]]:
    if not images:
        if image_frames or image_strengths:
            raise ValueError("image_frames and image_strengths require images uploads")
        return []

    frames = _optional_int_list(image_frames)
    strengths = _optional_float_list(image_strengths)
    if frames is not None and len(frames) != len(images):
        raise ValueError("image_frames count must match images count")
    if strengths is not None and len(strengths) != len(images):
        raise ValueError("image_strengths count must match images count")

    payload: list[dict[str, object]] = []
    for index, image in enumerate(images):
        row: dict[str, object] = {
            "image_bytes": await image.read(),
            "image_filename": image.filename,
        }
        if frames is not None:
            row["frame"] = frames[index]
        if strengths is not None:
            row["strength"] = strengths[index]
        payload.append(row)
    return payload


def _optional_int_list(value: str | None) -> list[int] | None:
    if value is None or not value.strip():
        return None
    return [int(item) for item in _csv_items(value)]


def _optional_float_list(value: str | None) -> list[float] | None:
    if value is None or not value.strip():
        return None
    return [float(item) for item in _csv_items(value)]


def _csv_items(value: str) -> list[str]:
    items = [item.strip() for item in value.split(",") if item.strip()]
    if not items:
        raise ValueError("comma-separated list must not be empty")
    return items


def _write_upload_to_temp(data: bytes, suffix: str) -> Path:
    fd, name = tempfile.mkstemp(prefix="serverfactory-", suffix=suffix)
    with os.fdopen(fd, "wb") as handle:
        handle.write(data)
    return Path(name)
