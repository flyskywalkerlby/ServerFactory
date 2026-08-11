from __future__ import annotations

from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any

import yaml


DEFAULT_API_TOKEN = "serverfactory-token"


@dataclass(frozen=True)
class VoxCPM2Config:
    path: Path = Path("/mnt/d/Models/TTS/VoxCPM2")
    device: str = "cuda"
    load_denoiser: bool = False
    optimize: bool = False
    cfg_value: float = 2.0
    inference_timesteps: int = 10
    runs_root: Path = Path("/home/lby/GitHub/ServerFactory/runs/voxcpm2")


@dataclass(frozen=True)
class FasterWhisperConfig:
    path: Path = Path("/mnt/d/Models/ASR/faster-whisper-large-v3")
    device: str = "cuda"
    compute_type: str = "float16"
    language: str | None = "zh"
    beam_size: int = 5
    vad_filter: bool = True


@dataclass(frozen=True)
class IndexTTS2Config:
    path: Path = Path("/mnt/d/Novel2Anime/models/TTS/IndexTTS-2")
    vendor_root: Path = Path("/home/lby/GitHub/NovelToAnime/server/tts/index_tts/vendor/index_tts")
    device: str = "cuda:0"
    use_fp16: bool = False
    use_cuda_kernel: bool = False
    runtime: str = "worker"
    conda_env: str = "indextts"
    conda_executable: str = "conda"
    runner_timeout_seconds: float = 900.0
    emo_alpha: float = 0.55
    max_text_tokens_per_segment: int = 120
    runs_root: Path = Path("/home/lby/GitHub/ServerFactory/runs/indextts2")


@dataclass(frozen=True)
class Sam3ImageConfig:
    checkpoint: Path = Path("/mnt/d/Novel2Anime/models/image/segmentation/sam3/sam3.pt")
    upstream_root: Path = Path("/home/lby/GitHub/model_exploration/sam3/_upstream")
    device: str = "cuda"
    resolution: int = 1008
    confidence_threshold: float = 0.35
    use_autocast: bool = True


@dataclass(frozen=True)
class ComfyUIWorkflowConfig:
    server: str = "http://127.0.0.1:8188"
    windows_bridge: bool = True
    scripts_root: Path = Path("/home/lby/GitHub/NovelToAnime/server/comfyui/scripts")
    input_root: Path = Path("/mnt/d/StableDiffusion/ComfyUI_windows_portable_nvidia/ComfyUI/input")
    timeout: float = 7200.0
    poll_interval: float = 1.0


@dataclass(frozen=True)
class ZImageT2IConfig:
    base_workflow: Path = Path(
        "/home/lby/GitHub/NovelToAnime/server/comfyui/zimage/workflows/zimage_t2i_no_lora_api.json"
    )
    server: str = "http://127.0.0.1:8188"
    windows_bridge: bool = True
    scripts_root: Path = Path("/home/lby/GitHub/NovelToAnime/server/comfyui/scripts")
    input_root: Path = Path("/mnt/d/StableDiffusion/ComfyUI_windows_portable_nvidia/ComfyUI/input")
    timeout: float = 7200.0
    poll_interval: float = 1.0
    negative_prompt: str = ""
    width: int = 1280
    height: int = 720
    steps: int = 8
    cfg: float = 1.0
    denoise: float = 1.0
    batch_size: int = 1
    filename_prefix: str = "serverfactory/zimage"


@dataclass(frozen=True)
class ZImageI2IConfig:
    base_workflow: Path = Path(
        "/home/lby/GitHub/NovelToAnime/server/comfyui/zimage/workflows/zimage_t2i_no_lora_api.json"
    )
    server: str = "http://127.0.0.1:8188"
    windows_bridge: bool = True
    scripts_root: Path = Path("/home/lby/GitHub/NovelToAnime/server/comfyui/scripts")
    input_root: Path = Path("/mnt/d/StableDiffusion/ComfyUI_windows_portable_nvidia/ComfyUI/input")
    timeout: float = 7200.0
    poll_interval: float = 1.0
    negative_prompt: str = ""
    steps: int = 8
    cfg: float = 1.0
    denoise: float = 0.45
    filename_prefix: str = "serverfactory/zimage-i2i"
    input_subdir: str = "serverfactory/zimage-i2i"


@dataclass(frozen=True)
class Flux2KleinConfig:
    base_workflow: Path = Path(
        "/home/lby/GitHub/model_exploration/flux2_klein/_novel_visual_engine_port/workflows/flux2_klein_4b_edit.json"
    )
    server: str = "http://127.0.0.1:8188"
    windows_bridge: bool = True
    scripts_root: Path = Path("/home/lby/GitHub/NovelToAnime/server/comfyui/scripts")
    input_root: Path = Path("/mnt/d/StableDiffusion/ComfyUI_windows_portable_nvidia/ComfyUI/input")
    timeout: float = 7200.0
    poll_interval: float = 1.0
    negative_prompt: str = ""
    steps: int = 4
    cfg: float = 1.0
    megapixels: float = 1.0
    batch_size: int = 1
    filename_prefix: str = "serverfactory/flux2-klein"
    input_subdir: str = "serverfactory/flux2-klein"


@dataclass(frozen=True)
class BlenderPythonConfig:
    blender_exe: Path = Path("/mnt/d/Blender/Blender5.1/blender.exe")
    runs_root: Path = Path("/home/lby/GitHub/ServerFactory/runs/blender")
    timeout: float = 7200.0
    max_return_file_bytes: int = 100 * 1024 * 1024


@dataclass(frozen=True)
class LTX23VideoConfig:
    base_workflow: Path = Path(
        "/home/lby/GitHub/NovelToAnime/server/comfyui/ltx2_3/workflows/ltx23_aio_low_vram_api.json"
    )
    vendor_root: Path = Path("/home/lby/GitHub/NovelToAnime/server/comfyui/ltx2_3")
    server: str = "http://127.0.0.1:8188"
    windows_bridge: bool = True
    scripts_root: Path = Path("/home/lby/GitHub/NovelToAnime/server/comfyui/scripts")
    input_root: Path = Path("/mnt/d/StableDiffusion/ComfyUI_windows_portable_nvidia/ComfyUI/input")
    timeout: float = 7200.0
    poll_interval: float = 1.0
    negative_prompt: str = "blurry, low resolution, watermark"
    width: int = 1280
    height: int = 720
    fps: float = 30.0
    seconds: int = 3
    steps: int = 8
    filename_prefix: str = "serverfactory/ltx23"
    input_subdir: str = "serverfactory/ltx23"


@dataclass(frozen=True)
class ModelsConfig:
    voxcpm2_tts: VoxCPM2Config = field(default_factory=VoxCPM2Config)
    faster_whisper_large_v3: FasterWhisperConfig = field(default_factory=FasterWhisperConfig)
    indextts2: IndexTTS2Config = field(default_factory=IndexTTS2Config)
    sam3_image: Sam3ImageConfig = field(default_factory=Sam3ImageConfig)
    comfyui_workflow: ComfyUIWorkflowConfig = field(default_factory=ComfyUIWorkflowConfig)
    zimage_t2i: ZImageT2IConfig = field(default_factory=ZImageT2IConfig)
    zimage_i2i: ZImageI2IConfig = field(default_factory=ZImageI2IConfig)
    flux2_klein: Flux2KleinConfig = field(default_factory=Flux2KleinConfig)
    blender_python: BlenderPythonConfig = field(default_factory=BlenderPythonConfig)
    ltx23_video: LTX23VideoConfig = field(default_factory=LTX23VideoConfig)


@dataclass(frozen=True)
class Settings:
    host: str = "127.0.0.1"
    port: int = 8866
    api_token: str | None = DEFAULT_API_TOKEN
    models: ModelsConfig = field(default_factory=ModelsConfig)


def load_config(path: Path | str | None) -> Settings:
    settings = Settings()
    if path is None:
        return settings

    config_path = Path(path)
    raw = yaml.safe_load(config_path.read_text(encoding="utf-8")) or {}
    if not isinstance(raw, dict):
        raise ValueError("Config file must contain a YAML mapping.")
    return _apply_settings(settings, raw)


def _apply_settings(settings: Settings, raw: dict[str, Any]) -> Settings:
    models_raw = raw.get("models") or {}
    if not isinstance(models_raw, dict):
        raise ValueError("Config field 'models' must be a mapping.")

    return replace(
        settings,
        host=str(raw.get("host", settings.host)),
        port=int(raw.get("port", settings.port)),
        api_token=raw.get("api_token", settings.api_token),
        models=replace(
            settings.models,
            voxcpm2_tts=_apply_voxcpm2(
                settings.models.voxcpm2_tts,
                _mapping(models_raw.get("voxcpm2_tts") or {}, "models.voxcpm2_tts"),
            ),
            faster_whisper_large_v3=_apply_faster_whisper(
                settings.models.faster_whisper_large_v3,
                _mapping(
                    models_raw.get("faster_whisper_large_v3") or {},
                    "models.faster_whisper_large_v3",
                ),
            ),
            indextts2=_apply_indextts2(
                settings.models.indextts2,
                _mapping(models_raw.get("indextts2") or {}, "models.indextts2"),
            ),
            sam3_image=_apply_sam3_image(
                settings.models.sam3_image,
                _mapping(models_raw.get("sam3_image") or {}, "models.sam3_image"),
            ),
            comfyui_workflow=_apply_comfyui_workflow(
                settings.models.comfyui_workflow,
                _mapping(models_raw.get("comfyui_workflow") or {}, "models.comfyui_workflow"),
            ),
            zimage_t2i=_apply_zimage_t2i(
                settings.models.zimage_t2i,
                _mapping(models_raw.get("zimage_t2i") or {}, "models.zimage_t2i"),
            ),
            zimage_i2i=_apply_zimage_i2i(
                settings.models.zimage_i2i,
                _mapping(models_raw.get("zimage_i2i") or {}, "models.zimage_i2i"),
            ),
            flux2_klein=_apply_flux2_klein(
                settings.models.flux2_klein,
                _mapping(models_raw.get("flux2_klein") or {}, "models.flux2_klein"),
            ),
            blender_python=_apply_blender_python(
                settings.models.blender_python,
                _mapping(models_raw.get("blender_python") or {}, "models.blender_python"),
            ),
            ltx23_video=_apply_ltx23_video(
                settings.models.ltx23_video,
                _mapping(models_raw.get("ltx23_video") or {}, "models.ltx23_video"),
            ),
        ),
    )


def _apply_voxcpm2(config: VoxCPM2Config, raw: dict[str, Any]) -> VoxCPM2Config:
    return replace(
        config,
        path=Path(raw.get("path", config.path)),
        device=str(raw.get("device", config.device)),
        load_denoiser=bool(raw.get("load_denoiser", config.load_denoiser)),
        optimize=bool(raw.get("optimize", config.optimize)),
        cfg_value=float(raw.get("cfg_value", config.cfg_value)),
        inference_timesteps=int(raw.get("inference_timesteps", config.inference_timesteps)),
        runs_root=Path(raw.get("runs_root", config.runs_root)),
    )


def _apply_faster_whisper(config: FasterWhisperConfig, raw: dict[str, Any]) -> FasterWhisperConfig:
    language = raw.get("language", config.language)
    if language is not None:
        language = str(language)

    return replace(
        config,
        path=Path(raw.get("path", config.path)),
        device=str(raw.get("device", config.device)),
        compute_type=str(raw.get("compute_type", config.compute_type)),
        language=language,
        beam_size=int(raw.get("beam_size", config.beam_size)),
        vad_filter=bool(raw.get("vad_filter", config.vad_filter)),
    )


def _apply_indextts2(config: IndexTTS2Config, raw: dict[str, Any]) -> IndexTTS2Config:
    return replace(
        config,
        path=Path(raw.get("path", config.path)),
        vendor_root=Path(raw.get("vendor_root", config.vendor_root)),
        device=str(raw.get("device", config.device)),
        use_fp16=bool(raw.get("use_fp16", config.use_fp16)),
        use_cuda_kernel=bool(raw.get("use_cuda_kernel", config.use_cuda_kernel)),
        runtime=str(raw.get("runtime", config.runtime)),
        conda_env=str(raw.get("conda_env", config.conda_env)),
        conda_executable=str(raw.get("conda_executable", config.conda_executable)),
        runner_timeout_seconds=float(
            raw.get("runner_timeout_seconds", config.runner_timeout_seconds)
        ),
        emo_alpha=float(raw.get("emo_alpha", config.emo_alpha)),
        max_text_tokens_per_segment=int(
            raw.get("max_text_tokens_per_segment", config.max_text_tokens_per_segment)
        ),
        runs_root=Path(raw.get("runs_root", config.runs_root)),
    )


def _apply_sam3_image(config: Sam3ImageConfig, raw: dict[str, Any]) -> Sam3ImageConfig:
    return replace(
        config,
        checkpoint=Path(raw.get("checkpoint", config.checkpoint)),
        upstream_root=Path(raw.get("upstream_root", config.upstream_root)),
        device=str(raw.get("device", config.device)),
        resolution=int(raw.get("resolution", config.resolution)),
        confidence_threshold=float(raw.get("confidence_threshold", config.confidence_threshold)),
        use_autocast=bool(raw.get("use_autocast", config.use_autocast)),
    )


def _apply_comfyui_workflow(
    config: ComfyUIWorkflowConfig, raw: dict[str, Any]
) -> ComfyUIWorkflowConfig:
    return replace(
        config,
        server=str(raw.get("server", config.server)),
        windows_bridge=bool(raw.get("windows_bridge", config.windows_bridge)),
        scripts_root=Path(raw.get("scripts_root", config.scripts_root)),
        input_root=Path(raw.get("input_root", config.input_root)),
        timeout=float(raw.get("timeout", config.timeout)),
        poll_interval=float(raw.get("poll_interval", config.poll_interval)),
    )


def _apply_zimage_t2i(config: ZImageT2IConfig, raw: dict[str, Any]) -> ZImageT2IConfig:
    return replace(
        config,
        base_workflow=Path(raw.get("base_workflow", config.base_workflow)),
        server=str(raw.get("server", config.server)),
        windows_bridge=bool(raw.get("windows_bridge", config.windows_bridge)),
        scripts_root=Path(raw.get("scripts_root", config.scripts_root)),
        input_root=Path(raw.get("input_root", config.input_root)),
        timeout=float(raw.get("timeout", config.timeout)),
        poll_interval=float(raw.get("poll_interval", config.poll_interval)),
        negative_prompt=str(raw.get("negative_prompt", config.negative_prompt)),
        width=int(raw.get("width", config.width)),
        height=int(raw.get("height", config.height)),
        steps=int(raw.get("steps", config.steps)),
        cfg=float(raw.get("cfg", config.cfg)),
        denoise=float(raw.get("denoise", config.denoise)),
        batch_size=int(raw.get("batch_size", config.batch_size)),
        filename_prefix=str(raw.get("filename_prefix", config.filename_prefix)),
    )


def _apply_zimage_i2i(config: ZImageI2IConfig, raw: dict[str, Any]) -> ZImageI2IConfig:
    return replace(
        config,
        base_workflow=Path(raw.get("base_workflow", config.base_workflow)),
        server=str(raw.get("server", config.server)),
        windows_bridge=bool(raw.get("windows_bridge", config.windows_bridge)),
        scripts_root=Path(raw.get("scripts_root", config.scripts_root)),
        input_root=Path(raw.get("input_root", config.input_root)),
        timeout=float(raw.get("timeout", config.timeout)),
        poll_interval=float(raw.get("poll_interval", config.poll_interval)),
        negative_prompt=str(raw.get("negative_prompt", config.negative_prompt)),
        steps=int(raw.get("steps", config.steps)),
        cfg=float(raw.get("cfg", config.cfg)),
        denoise=float(raw.get("denoise", config.denoise)),
        filename_prefix=str(raw.get("filename_prefix", config.filename_prefix)),
        input_subdir=str(raw.get("input_subdir", config.input_subdir)),
    )


def _apply_flux2_klein(config: Flux2KleinConfig, raw: dict[str, Any]) -> Flux2KleinConfig:
    return replace(
        config,
        base_workflow=Path(raw.get("base_workflow", config.base_workflow)),
        server=str(raw.get("server", config.server)),
        windows_bridge=bool(raw.get("windows_bridge", config.windows_bridge)),
        scripts_root=Path(raw.get("scripts_root", config.scripts_root)),
        input_root=Path(raw.get("input_root", config.input_root)),
        timeout=float(raw.get("timeout", config.timeout)),
        poll_interval=float(raw.get("poll_interval", config.poll_interval)),
        negative_prompt=str(raw.get("negative_prompt", config.negative_prompt)),
        steps=int(raw.get("steps", config.steps)),
        cfg=float(raw.get("cfg", config.cfg)),
        megapixels=float(raw.get("megapixels", config.megapixels)),
        batch_size=int(raw.get("batch_size", config.batch_size)),
        filename_prefix=str(raw.get("filename_prefix", config.filename_prefix)),
        input_subdir=str(raw.get("input_subdir", config.input_subdir)),
    )


def _apply_blender_python(
    config: BlenderPythonConfig, raw: dict[str, Any]
) -> BlenderPythonConfig:
    return replace(
        config,
        blender_exe=Path(raw.get("blender_exe", config.blender_exe)),
        runs_root=Path(raw.get("runs_root", config.runs_root)),
        timeout=float(raw.get("timeout", config.timeout)),
        max_return_file_bytes=int(
            raw.get("max_return_file_bytes", config.max_return_file_bytes)
        ),
    )


def _apply_ltx23_video(config: LTX23VideoConfig, raw: dict[str, Any]) -> LTX23VideoConfig:
    return replace(
        config,
        base_workflow=Path(raw.get("base_workflow", config.base_workflow)),
        vendor_root=Path(raw.get("vendor_root", config.vendor_root)),
        server=str(raw.get("server", config.server)),
        windows_bridge=bool(raw.get("windows_bridge", config.windows_bridge)),
        scripts_root=Path(raw.get("scripts_root", config.scripts_root)),
        input_root=Path(raw.get("input_root", config.input_root)),
        timeout=float(raw.get("timeout", config.timeout)),
        poll_interval=float(raw.get("poll_interval", config.poll_interval)),
        negative_prompt=str(raw.get("negative_prompt", config.negative_prompt)),
        width=int(raw.get("width", config.width)),
        height=int(raw.get("height", config.height)),
        fps=float(raw.get("fps", config.fps)),
        seconds=int(raw.get("seconds", config.seconds)),
        steps=int(raw.get("steps", config.steps)),
        filename_prefix=str(raw.get("filename_prefix", config.filename_prefix)),
        input_subdir=str(raw.get("input_subdir", config.input_subdir)),
    )


def _mapping(value: Any, field_name: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise ValueError(f"Config field '{field_name}' must be a mapping.")
    return value
