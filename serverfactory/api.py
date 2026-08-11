from __future__ import annotations

import base64
import os
import tempfile
import time
import uuid
from dataclasses import asdict
from pathlib import Path
from typing import Annotated, Any

from fastapi import Depends, FastAPI, File, Form, Header, Request, UploadFile
from fastapi.exceptions import RequestValidationError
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
    emo_audio_prompt: str | None = None
    use_emo_text: bool | None = None
    emo_text: str | None = None
    emotion: str | None = None
    delivery: str | None = None
    intensity: str | None = None
    use_random: bool | None = None
    interval_silence: int | None = None
    max_text_tokens_per_segment: int | None = None
    do_sample: bool | None = None
    top_p: float | None = None
    top_k: int | None = None
    temperature: float | None = None
    length_penalty: float | None = None
    num_beams: int | None = None
    repetition_penalty: float | None = None
    max_mel_tokens: int | None = None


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

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(request: Request, _: RequestValidationError) -> JSONResponse:
        return _error_response(
            422,
            "validation_error",
            _validation_error_message(request),
        )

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
            emo_audio_prompt=request.emo_audio_prompt,
            emo_vector=request.emo_vector,
            emo_alpha=request.emo_alpha,
            use_emo_text=request.use_emo_text,
            emo_text=request.emo_text,
            emotion=request.emotion,
            delivery=request.delivery,
            intensity=request.intensity,
            use_random=request.use_random,
            interval_silence=request.interval_silence,
            max_text_tokens_per_segment=request.max_text_tokens_per_segment,
            do_sample=request.do_sample,
            top_p=request.top_p,
            top_k=request.top_k,
            temperature=request.temperature,
            length_penalty=request.length_penalty,
            num_beams=request.num_beams,
            repetition_penalty=request.repetition_penalty,
            max_mel_tokens=request.max_mel_tokens,
        )
        return Response(content=audio, media_type=media_type)

    @app.post("/v1/audio/speech/voxcpm2", dependencies=[Depends(require_auth)])
    async def voxcpm2_speech(
        model: Annotated[str, Form()],
        input: Annotated[str, Form()],
        reference_audio: Annotated[UploadFile | None, File()] = None,
        prompt_audio: Annotated[UploadFile | None, File()] = None,
        prompt_text: Annotated[str | None, Form()] = None,
        voice_instruction: Annotated[str | None, Form()] = None,
        response_format: Annotated[str, Form()] = "wav",
        cfg_value: Annotated[float | None, Form()] = None,
        inference_timesteps: Annotated[int | None, Form()] = None,
        normalize: Annotated[bool | None, Form()] = None,
        denoise: Annotated[bool | None, Form()] = None,
        min_len: Annotated[int | None, Form()] = None,
        max_len: Annotated[int | None, Form()] = None,
        retry_badcase: Annotated[bool | None, Form()] = None,
        retry_badcase_max_times: Annotated[int | None, Form()] = None,
        retry_badcase_ratio_threshold: Annotated[float | None, Form()] = None,
    ) -> Response:
        provider = _provider_for(registry, model, "tts")
        synthesize = getattr(provider, "synthesize", None)
        if synthesize is None:
            raise APIError(400, "unsupported_model", f"Model '{model}' does not support TTS.")

        run_dir = settings.models.voxcpm2_tts.runs_root / _run_id()
        input_dir = run_dir / "inputs"
        input_dir.mkdir(parents=True, exist_ok=True)
        reference_path = await _write_optional_upload(reference_audio, input_dir, "reference")
        prompt_path = await _write_optional_upload(prompt_audio, input_dir, "prompt")
        try:
            audio, media_type = synthesize(
                input,
                response_format=response_format,
                cfg_value=cfg_value,
                inference_timesteps=inference_timesteps,
                reference_wav_path=str(reference_path) if reference_path else None,
                prompt_wav_path=str(prompt_path) if prompt_path else None,
                prompt_text=prompt_text,
                voice_instruction=voice_instruction,
                normalize=normalize,
                denoise=denoise,
                min_len=min_len,
                max_len=max_len,
                retry_badcase=retry_badcase,
                retry_badcase_max_times=retry_badcase_max_times,
                retry_badcase_ratio_threshold=retry_badcase_ratio_threshold,
            )
        except ValueError as exc:
            raise APIError(400, "invalid_voxcpm2_request", str(exc)) from exc
        return Response(content=audio, media_type=media_type)

    @app.post("/v1/audio/speech/indextts2", dependencies=[Depends(require_auth)])
    async def indextts2_speech(
        model: Annotated[str, Form()],
        input: Annotated[str, Form()],
        prompt_audio: Annotated[UploadFile | None, File()] = None,
        prompt_wav: Annotated[str | None, Form()] = None,
        emo_audio: Annotated[UploadFile | None, File()] = None,
        emo_audio_prompt: Annotated[str | None, Form()] = None,
        response_format: Annotated[str, Form()] = "wav",
        emo_vector: Annotated[str | None, Form()] = None,
        emo_alpha: Annotated[float | None, Form()] = None,
        use_emo_text: Annotated[bool | None, Form()] = None,
        emo_text: Annotated[str | None, Form()] = None,
        emotion: Annotated[str | None, Form()] = None,
        delivery: Annotated[str | None, Form()] = None,
        intensity: Annotated[str | None, Form()] = None,
        use_random: Annotated[bool | None, Form()] = None,
        interval_silence: Annotated[int | None, Form()] = None,
        max_text_tokens_per_segment: Annotated[int | None, Form()] = None,
        do_sample: Annotated[bool | None, Form()] = None,
        top_p: Annotated[float | None, Form()] = None,
        top_k: Annotated[int | None, Form()] = None,
        temperature: Annotated[float | None, Form()] = None,
        length_penalty: Annotated[float | None, Form()] = None,
        num_beams: Annotated[int | None, Form()] = None,
        repetition_penalty: Annotated[float | None, Form()] = None,
        max_mel_tokens: Annotated[int | None, Form()] = None,
    ) -> Response:
        provider = _provider_for(registry, model, "tts")
        synthesize = getattr(provider, "synthesize", None)
        if synthesize is None:
            raise APIError(400, "unsupported_model", f"Model '{model}' does not support TTS.")

        run_dir = settings.models.indextts2.runs_root / _run_id()
        input_dir = run_dir / "inputs"
        input_dir.mkdir(parents=True, exist_ok=True)
        prompt_path = await _write_optional_upload(prompt_audio, input_dir, "prompt")
        uploaded_emo_path = await _write_optional_upload(emo_audio, input_dir, "emo")
        server_prompt_wav = _clean_optional_string(prompt_wav)
        server_emo_audio_prompt = _clean_optional_string(emo_audio_prompt)
        if prompt_path is not None and server_prompt_wav is not None:
            raise APIError(400, "invalid_indextts2_request", "Use either prompt_audio or prompt_wav, not both.")
        if prompt_path is None and server_prompt_wav is None:
            raise APIError(400, "invalid_indextts2_request", "IndexTTS2 requires prompt_audio upload or prompt_wav server path.")
        if uploaded_emo_path is not None and server_emo_audio_prompt is not None:
            raise APIError(400, "invalid_indextts2_request", "Use either emo_audio or emo_audio_prompt, not both.")
        try:
            audio, media_type = synthesize(
                input,
                response_format=response_format,
                prompt_wav=str(prompt_path) if prompt_path is not None else server_prompt_wav,
                emo_audio_prompt=(
                    str(uploaded_emo_path)
                    if uploaded_emo_path is not None
                    else server_emo_audio_prompt
                ),
                emo_vector=_optional_float_list(emo_vector),
                emo_alpha=emo_alpha,
                use_emo_text=use_emo_text,
                emo_text=emo_text,
                emotion=emotion,
                delivery=delivery,
                intensity=intensity,
                use_random=use_random,
                interval_silence=interval_silence,
                max_text_tokens_per_segment=max_text_tokens_per_segment,
                do_sample=do_sample,
                top_p=top_p,
                top_k=top_k,
                temperature=temperature,
                length_penalty=length_penalty,
                num_beams=num_beams,
                repetition_penalty=repetition_penalty,
                max_mel_tokens=max_mel_tokens,
            )
        except ValueError as exc:
            raise APIError(400, "invalid_indextts2_request", str(exc)) from exc
        except TimeoutError as exc:
            raise APIError(504, "indextts2_generation_timeout", str(exc)) from exc
        except RuntimeError as exc:
            raise APIError(500, "indextts2_generation_failed", str(exc)) from exc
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
        megapixels: Annotated[float | None, Form()] = None,
        batch_size: Annotated[int | None, Form()] = None,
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
                megapixels=megapixels,
                batch_size=batch_size,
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
        request: Request,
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
            resolved_negative_prompt = await _optional_form_string(
                request, "negative_prompt", negative_prompt
            )
            image_inputs = await _video_image_inputs(images, image_frames, image_strengths)
            payload = generate_video(
                positive_prompt=positive_prompt,
                negative_prompt=resolved_negative_prompt,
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

    @app.post("/v1/blender/scripts", dependencies=[Depends(require_auth)])
    async def blender_scripts(
        script: Annotated[UploadFile, File()],
        model: Annotated[str, Form()],
        assets: Annotated[list[UploadFile] | None, File()] = None,
        params: Annotated[str | None, Form()] = None,
        return_files: Annotated[bool, Form()] = True,
        timeout: Annotated[float | None, Form()] = None,
    ) -> JSONResponse:
        provider = _provider_for(registry, model, "blender")
        run_script = getattr(provider, "run_script", None)
        if run_script is None:
            raise APIError(
                400,
                "unsupported_model",
                f"Model '{model}' does not support Blender script execution.",
            )

        try:
            payload = run_script(
                script_bytes=await script.read(),
                script_filename=script.filename,
                assets=await _asset_inputs(assets),
                params_json=params,
                return_files=return_files,
                timeout=timeout,
            )
        except ValueError as exc:
            raise APIError(400, "invalid_blender_request", str(exc)) from exc
        except TimeoutError as exc:
            raise APIError(504, "blender_script_timeout", str(exc)) from exc
        except RuntimeError as exc:
            raise APIError(500, "blender_script_failed", str(exc)) from exc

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


async def _optional_form_string(
    request: Request, name: str, parsed_value: str | None
) -> str | None:
    form = await request.form()
    if name not in form:
        return parsed_value
    value = form.get(name)
    if value is None:
        return ""
    return str(value)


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


def _validation_error_message(request: Request) -> str:
    content_type = request.headers.get("content-type", "").split(";", maxsplit=1)[0]
    if request.url.path == "/v1/audio/speech" and content_type == "multipart/form-data":
        return (
            "/v1/audio/speech expects application/json; received multipart/form-data. "
            "Use /v1/audio/speech/voxcpm2 for VoxCPM2 audio uploads, "
            "/v1/audio/speech/indextts2 for IndexTTS2 audio uploads, or send JSON "
            "with prompt_wav as a server-accessible path."
        )
    return f"Request validation failed for {request.method} {request.url.path}."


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


def _clean_optional_string(value: str | None) -> str | None:
    if value is None:
        return None
    value = value.strip()
    return value or None


async def _asset_inputs(assets: list[UploadFile] | None) -> list[dict[str, object]]:
    if not assets:
        return []
    return [
        {"filename": asset.filename, "content": await asset.read()}
        for asset in assets
    ]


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


async def _write_optional_upload(
    upload: UploadFile | None, directory: Path, prefix: str
) -> Path | None:
    if upload is None:
        return None
    suffix = Path(upload.filename or f"{prefix}.wav").suffix or ".wav"
    path = directory / f"{prefix}{suffix}"
    path.write_bytes(await upload.read())
    return path


def _run_id() -> str:
    return f"{time.strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:8]}"
