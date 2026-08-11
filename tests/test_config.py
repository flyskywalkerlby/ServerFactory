from pathlib import Path

from serverfactory.config import DEFAULT_API_TOKEN, load_config


def test_default_config_targets_known_local_audio_models() -> None:
    settings = load_config(None)

    assert settings.host == "127.0.0.1"
    assert settings.port == 8866
    assert settings.api_token == DEFAULT_API_TOKEN
    assert settings.models.voxcpm2_tts.path == Path("/mnt/d/Models/TTS/VoxCPM2")
    assert settings.models.voxcpm2_tts.runs_root == Path(
        "/home/lby/GitHub/ServerFactory/runs/voxcpm2"
    )
    assert settings.models.faster_whisper_large_v3.path == Path(
        "/mnt/d/Models/ASR/faster-whisper-large-v3"
    )
    assert settings.models.faster_whisper_large_v3.device == "cuda"
    assert settings.models.faster_whisper_large_v3.compute_type == "float16"
    assert settings.models.indextts2.path == Path("/mnt/d/Novel2Anime/models/TTS/IndexTTS-2")
    assert settings.models.indextts2.vendor_root == Path(
        "/home/lby/GitHub/NovelToAnime/server/tts/index_tts/vendor/index_tts"
    )
    assert settings.models.indextts2.device == "cuda:0"
    assert settings.models.indextts2.use_fp16 is False
    assert settings.models.indextts2.use_cuda_kernel is False
    assert settings.models.indextts2.runtime == "worker"
    assert settings.models.indextts2.conda_env == "indextts"
    assert settings.models.indextts2.conda_executable == "conda"
    assert settings.models.indextts2.runner_timeout_seconds == 900.0
    assert settings.models.indextts2.emo_alpha == 0.55
    assert settings.models.indextts2.max_text_tokens_per_segment == 120
    assert settings.models.indextts2.runs_root == Path(
        "/home/lby/GitHub/ServerFactory/runs/indextts2"
    )
    assert settings.models.sam3_image.checkpoint == Path(
        "/mnt/d/Novel2Anime/models/image/segmentation/sam3/sam3.pt"
    )
    assert settings.models.sam3_image.upstream_root == Path(
        "/home/lby/GitHub/model_exploration/sam3/_upstream"
    )
    assert settings.models.sam3_image.device == "cuda"
    assert settings.models.sam3_image.resolution == 1008
    assert settings.models.sam3_image.confidence_threshold == 0.35
    assert settings.models.sam3_image.use_autocast is True
    assert settings.models.comfyui_workflow.server == "http://127.0.0.1:8188"
    assert settings.models.comfyui_workflow.windows_bridge is True
    assert settings.models.comfyui_workflow.scripts_root == Path(
        "/home/lby/GitHub/NovelToAnime/server/comfyui/scripts"
    )
    assert settings.models.comfyui_workflow.input_root == Path(
        "/mnt/d/StableDiffusion/ComfyUI_windows_portable_nvidia/ComfyUI/input"
    )
    assert settings.models.comfyui_workflow.timeout == 7200.0
    assert settings.models.comfyui_workflow.poll_interval == 1.0
    assert settings.models.zimage_t2i.base_workflow == Path(
        "/home/lby/GitHub/NovelToAnime/server/comfyui/zimage/workflows/zimage_t2i_no_lora_api.json"
    )
    assert settings.models.zimage_t2i.server == "http://127.0.0.1:8188"
    assert settings.models.zimage_t2i.windows_bridge is True
    assert settings.models.zimage_t2i.scripts_root == Path(
        "/home/lby/GitHub/NovelToAnime/server/comfyui/scripts"
    )
    assert settings.models.zimage_t2i.input_root == Path(
        "/mnt/d/StableDiffusion/ComfyUI_windows_portable_nvidia/ComfyUI/input"
    )
    assert settings.models.zimage_t2i.timeout == 7200.0
    assert settings.models.zimage_t2i.poll_interval == 1.0
    assert settings.models.zimage_t2i.negative_prompt == ""
    assert settings.models.zimage_t2i.width == 1280
    assert settings.models.zimage_t2i.height == 720
    assert settings.models.zimage_t2i.steps == 8
    assert settings.models.zimage_t2i.cfg == 1.0
    assert settings.models.zimage_t2i.denoise == 1.0
    assert settings.models.zimage_t2i.batch_size == 1
    assert settings.models.zimage_t2i.filename_prefix == "serverfactory/zimage"
    assert settings.models.zimage_i2i.base_workflow == Path(
        "/home/lby/GitHub/NovelToAnime/server/comfyui/zimage/workflows/zimage_t2i_no_lora_api.json"
    )
    assert settings.models.zimage_i2i.server == "http://127.0.0.1:8188"
    assert settings.models.zimage_i2i.windows_bridge is True
    assert settings.models.zimage_i2i.scripts_root == Path(
        "/home/lby/GitHub/NovelToAnime/server/comfyui/scripts"
    )
    assert settings.models.zimage_i2i.input_root == Path(
        "/mnt/d/StableDiffusion/ComfyUI_windows_portable_nvidia/ComfyUI/input"
    )
    assert settings.models.zimage_i2i.timeout == 7200.0
    assert settings.models.zimage_i2i.poll_interval == 1.0
    assert settings.models.zimage_i2i.negative_prompt == ""
    assert settings.models.zimage_i2i.steps == 8
    assert settings.models.zimage_i2i.cfg == 1.0
    assert settings.models.zimage_i2i.denoise == 0.45
    assert settings.models.zimage_i2i.filename_prefix == "serverfactory/zimage-i2i"
    assert settings.models.zimage_i2i.input_subdir == "serverfactory/zimage-i2i"
    assert settings.models.flux2_klein.base_workflow == Path(
        "/home/lby/GitHub/model_exploration/flux2_klein/_novel_visual_engine_port/workflows/flux2_klein_4b_edit.json"
    )
    assert settings.models.flux2_klein.server == "http://127.0.0.1:8188"
    assert settings.models.flux2_klein.windows_bridge is True
    assert settings.models.flux2_klein.scripts_root == Path(
        "/home/lby/GitHub/NovelToAnime/server/comfyui/scripts"
    )
    assert settings.models.flux2_klein.input_root == Path(
        "/mnt/d/StableDiffusion/ComfyUI_windows_portable_nvidia/ComfyUI/input"
    )
    assert settings.models.flux2_klein.timeout == 7200.0
    assert settings.models.flux2_klein.poll_interval == 1.0
    assert settings.models.flux2_klein.negative_prompt == ""
    assert settings.models.flux2_klein.steps == 4
    assert settings.models.flux2_klein.cfg == 1.0
    assert settings.models.flux2_klein.megapixels == 1.0
    assert settings.models.flux2_klein.batch_size == 1
    assert settings.models.flux2_klein.filename_prefix == "serverfactory/flux2-klein"
    assert settings.models.flux2_klein.input_subdir == "serverfactory/flux2-klein"
    assert settings.models.blender_python.blender_exe == Path(
        "/mnt/d/Blender/Blender5.1/blender.exe"
    )
    assert settings.models.blender_python.runs_root == Path(
        "/home/lby/GitHub/ServerFactory/runs/blender"
    )
    assert settings.models.blender_python.timeout == 7200.0
    assert settings.models.blender_python.max_return_file_bytes == 100 * 1024 * 1024
    assert settings.models.ltx23_video.base_workflow == Path(
        "/home/lby/GitHub/NovelToAnime/server/comfyui/ltx2_3/workflows/ltx23_aio_low_vram_api.json"
    )
    assert settings.models.ltx23_video.vendor_root == Path(
        "/home/lby/GitHub/NovelToAnime/server/comfyui/ltx2_3"
    )
    assert settings.models.ltx23_video.server == "http://127.0.0.1:8188"
    assert settings.models.ltx23_video.windows_bridge is True
    assert settings.models.ltx23_video.scripts_root == Path(
        "/home/lby/GitHub/NovelToAnime/server/comfyui/scripts"
    )
    assert settings.models.ltx23_video.input_root == Path(
        "/mnt/d/StableDiffusion/ComfyUI_windows_portable_nvidia/ComfyUI/input"
    )
    assert settings.models.ltx23_video.timeout == 7200.0
    assert settings.models.ltx23_video.poll_interval == 1.0
    assert settings.models.ltx23_video.negative_prompt == "blurry, low resolution, watermark"
    assert settings.models.ltx23_video.width == 1280
    assert settings.models.ltx23_video.height == 720
    assert settings.models.ltx23_video.fps == 30.0
    assert settings.models.ltx23_video.seconds == 3
    assert settings.models.ltx23_video.steps == 8
    assert settings.models.ltx23_video.filename_prefix == "serverfactory/ltx23"
    assert settings.models.ltx23_video.input_subdir == "serverfactory/ltx23"


def test_config_can_be_overridden_from_yaml(tmp_path: Path) -> None:
    config_path = tmp_path / "serverfactory.yaml"
    config_path.write_text(
        """
host: 0.0.0.0
port: 9010
api_token: local-secret
models:
  voxcpm2_tts:
    path: /models/tts
    device: cpu
    load_denoiser: true
    optimize: false
    runs_root: /srv/serverfactory/voxcpm2-runs
  faster_whisper_large_v3:
    path: /models/asr
    device: cpu
    compute_type: int8
    language: en
    beam_size: 3
  indextts2:
    path: /models/indextts2
    vendor_root: /vendor/index_tts
    device: cpu
    use_fp16: true
    use_cuda_kernel: true
    runtime: in_process
    conda_env: custom-index
    conda_executable: /opt/conda/bin/conda
    runner_timeout_seconds: 33
    emo_alpha: 0.7
    max_text_tokens_per_segment: 88
    runs_root: /srv/serverfactory/indextts2-runs
  sam3_image:
    checkpoint: /models/sam3/sam3.pt
    upstream_root: /vendor/sam3
    device: cpu
    resolution: 768
    confidence_threshold: 0.42
    use_autocast: false
  comfyui_workflow:
    server: http://comfy:8188
    windows_bridge: false
    scripts_root: /scripts/comfyui
    input_root: /comfy/input
    timeout: 33
    poll_interval: 0.25
  zimage_t2i:
    base_workflow: /workflows/zimage.json
    server: http://comfy:8188
    windows_bridge: false
    scripts_root: /scripts/comfyui
    input_root: /comfy/input
    timeout: 44
    poll_interval: 0.5
    negative_prompt: low quality
    width: 1024
    height: 576
    steps: 12
    cfg: 1.5
    denoise: 0.9
    batch_size: 2
    filename_prefix: custom/zimage
  zimage_i2i:
    base_workflow: /workflows/zimage-i2i.json
    server: http://comfy-i2i:8188
    windows_bridge: false
    scripts_root: /scripts/comfyui-i2i
    input_root: /comfy/input-i2i
    timeout: 66
    poll_interval: 0.6
    negative_prompt: i2i low quality
    steps: 9
    cfg: 1.1
    denoise: 0.55
    filename_prefix: custom/zimage-i2i
    input_subdir: custom/uploaded-i2i
  flux2_klein:
    base_workflow: /workflows/flux2-klein.json
    server: http://comfy-flux:8188
    windows_bridge: false
    scripts_root: /scripts/comfyui-flux
    input_root: /comfy/input-flux
    timeout: 77
    poll_interval: 0.7
    negative_prompt: flux low quality
    steps: 7
    cfg: 1.2
    megapixels: 1.5
    batch_size: 2
    filename_prefix: custom/flux2-klein
    input_subdir: custom/uploaded-flux
  blender_python:
    blender_exe: /opt/blender/blender
    runs_root: /srv/serverfactory/blender-runs
    timeout: 123
    max_return_file_bytes: 456
  ltx23_video:
    base_workflow: /workflows/ltx23.json
    vendor_root: /vendor/ltx23
    server: http://comfy:8188
    windows_bridge: false
    scripts_root: /scripts/comfyui
    input_root: /comfy/input
    timeout: 55
    poll_interval: 0.75
    negative_prompt: bad video
    width: 960
    height: 544
    fps: 24
    seconds: 4
    steps: 10
    filename_prefix: custom/ltx23
    input_subdir: custom/uploaded-ltx23
""",
        encoding="utf-8",
    )

    settings = load_config(config_path)

    assert settings.host == "0.0.0.0"
    assert settings.port == 9010
    assert settings.api_token == "local-secret"
    assert settings.models.voxcpm2_tts.path == Path("/models/tts")
    assert settings.models.voxcpm2_tts.device == "cpu"
    assert settings.models.voxcpm2_tts.load_denoiser is True
    assert settings.models.voxcpm2_tts.optimize is False
    assert settings.models.voxcpm2_tts.runs_root == Path("/srv/serverfactory/voxcpm2-runs")
    assert settings.models.faster_whisper_large_v3.path == Path("/models/asr")
    assert settings.models.faster_whisper_large_v3.device == "cpu"
    assert settings.models.faster_whisper_large_v3.compute_type == "int8"
    assert settings.models.faster_whisper_large_v3.language == "en"
    assert settings.models.faster_whisper_large_v3.beam_size == 3
    assert settings.models.indextts2.path == Path("/models/indextts2")
    assert settings.models.indextts2.vendor_root == Path("/vendor/index_tts")
    assert settings.models.indextts2.device == "cpu"
    assert settings.models.indextts2.use_fp16 is True
    assert settings.models.indextts2.use_cuda_kernel is True
    assert settings.models.indextts2.runtime == "in_process"
    assert settings.models.indextts2.conda_env == "custom-index"
    assert settings.models.indextts2.conda_executable == "/opt/conda/bin/conda"
    assert settings.models.indextts2.runner_timeout_seconds == 33.0
    assert settings.models.indextts2.emo_alpha == 0.7
    assert settings.models.indextts2.max_text_tokens_per_segment == 88
    assert settings.models.indextts2.runs_root == Path("/srv/serverfactory/indextts2-runs")
    assert settings.models.sam3_image.checkpoint == Path("/models/sam3/sam3.pt")
    assert settings.models.sam3_image.upstream_root == Path("/vendor/sam3")
    assert settings.models.sam3_image.device == "cpu"
    assert settings.models.sam3_image.resolution == 768
    assert settings.models.sam3_image.confidence_threshold == 0.42
    assert settings.models.sam3_image.use_autocast is False
    assert settings.models.comfyui_workflow.server == "http://comfy:8188"
    assert settings.models.comfyui_workflow.windows_bridge is False
    assert settings.models.comfyui_workflow.scripts_root == Path("/scripts/comfyui")
    assert settings.models.comfyui_workflow.input_root == Path("/comfy/input")
    assert settings.models.comfyui_workflow.timeout == 33.0
    assert settings.models.comfyui_workflow.poll_interval == 0.25
    assert settings.models.zimage_t2i.base_workflow == Path("/workflows/zimage.json")
    assert settings.models.zimage_t2i.server == "http://comfy:8188"
    assert settings.models.zimage_t2i.windows_bridge is False
    assert settings.models.zimage_t2i.scripts_root == Path("/scripts/comfyui")
    assert settings.models.zimage_t2i.input_root == Path("/comfy/input")
    assert settings.models.zimage_t2i.timeout == 44.0
    assert settings.models.zimage_t2i.poll_interval == 0.5
    assert settings.models.zimage_t2i.negative_prompt == "low quality"
    assert settings.models.zimage_t2i.width == 1024
    assert settings.models.zimage_t2i.height == 576
    assert settings.models.zimage_t2i.steps == 12
    assert settings.models.zimage_t2i.cfg == 1.5
    assert settings.models.zimage_t2i.denoise == 0.9
    assert settings.models.zimage_t2i.batch_size == 2
    assert settings.models.zimage_t2i.filename_prefix == "custom/zimage"
    assert settings.models.zimage_i2i.base_workflow == Path("/workflows/zimage-i2i.json")
    assert settings.models.zimage_i2i.server == "http://comfy-i2i:8188"
    assert settings.models.zimage_i2i.windows_bridge is False
    assert settings.models.zimage_i2i.scripts_root == Path("/scripts/comfyui-i2i")
    assert settings.models.zimage_i2i.input_root == Path("/comfy/input-i2i")
    assert settings.models.zimage_i2i.timeout == 66.0
    assert settings.models.zimage_i2i.poll_interval == 0.6
    assert settings.models.zimage_i2i.negative_prompt == "i2i low quality"
    assert settings.models.zimage_i2i.steps == 9
    assert settings.models.zimage_i2i.cfg == 1.1
    assert settings.models.zimage_i2i.denoise == 0.55
    assert settings.models.zimage_i2i.filename_prefix == "custom/zimage-i2i"
    assert settings.models.zimage_i2i.input_subdir == "custom/uploaded-i2i"
    assert settings.models.flux2_klein.base_workflow == Path("/workflows/flux2-klein.json")
    assert settings.models.flux2_klein.server == "http://comfy-flux:8188"
    assert settings.models.flux2_klein.windows_bridge is False
    assert settings.models.flux2_klein.scripts_root == Path("/scripts/comfyui-flux")
    assert settings.models.flux2_klein.input_root == Path("/comfy/input-flux")
    assert settings.models.flux2_klein.timeout == 77.0
    assert settings.models.flux2_klein.poll_interval == 0.7
    assert settings.models.flux2_klein.negative_prompt == "flux low quality"
    assert settings.models.flux2_klein.steps == 7
    assert settings.models.flux2_klein.cfg == 1.2
    assert settings.models.flux2_klein.megapixels == 1.5
    assert settings.models.flux2_klein.batch_size == 2
    assert settings.models.flux2_klein.filename_prefix == "custom/flux2-klein"
    assert settings.models.flux2_klein.input_subdir == "custom/uploaded-flux"
    assert settings.models.blender_python.blender_exe == Path("/opt/blender/blender")
    assert settings.models.blender_python.runs_root == Path("/srv/serverfactory/blender-runs")
    assert settings.models.blender_python.timeout == 123.0
    assert settings.models.blender_python.max_return_file_bytes == 456
    assert settings.models.ltx23_video.base_workflow == Path("/workflows/ltx23.json")
    assert settings.models.ltx23_video.vendor_root == Path("/vendor/ltx23")
    assert settings.models.ltx23_video.server == "http://comfy:8188"
    assert settings.models.ltx23_video.windows_bridge is False
    assert settings.models.ltx23_video.scripts_root == Path("/scripts/comfyui")
    assert settings.models.ltx23_video.input_root == Path("/comfy/input")
    assert settings.models.ltx23_video.timeout == 55.0
    assert settings.models.ltx23_video.poll_interval == 0.75
    assert settings.models.ltx23_video.negative_prompt == "bad video"
    assert settings.models.ltx23_video.width == 960
    assert settings.models.ltx23_video.height == 544
    assert settings.models.ltx23_video.fps == 24.0
    assert settings.models.ltx23_video.seconds == 4
    assert settings.models.ltx23_video.steps == 10
    assert settings.models.ltx23_video.filename_prefix == "custom/ltx23"
    assert settings.models.ltx23_video.input_subdir == "custom/uploaded-ltx23"
