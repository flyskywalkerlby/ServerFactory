# ServerFactory

ServerFactory is a local model API gateway. The first target is audio:

- VoxCPM2 TTS from `/mnt/d/Models/TTS/VoxCPM2`
- IndexTTS2 from `/mnt/d/Novel2Anime/models/TTS/IndexTTS-2`
- faster-whisper large-v3 ASR from `/mnt/d/Models/ASR/faster-whisper-large-v3`
- SAM3 image segmentation from `/mnt/d/Novel2Anime/models/image/segmentation/sam3/sam3.pt`
- ZImage text-to-image through the existing Windows ComfyUI server
- ZImage image-to-image editing through the existing Windows ComfyUI server
- LTX2.3 video generation through the existing Windows ComfyUI server
- ComfyUI API workflows through the existing Windows ComfyUI server

The service is designed to run locally by default and can be exposed to other machines through SSH tunneling or by binding to a LAN interface with bearer-token auth enabled.
IndexTTS2 runs as a persistent worker in the existing `indextts` conda environment by default, so its dependency versions stay isolated from the main API process while the model stays loaded between requests.
ZImage, LTX2.3, and raw ComfyUI workflows use the existing NovelToAnime PowerShell bridge by default, so downstream callers only talk to ServerFactory.

## Development

```bash
python -m pip install -e ".[dev]"
python -m pytest -v
```

## Run

Start the API server with the fixed project script:

```bash
cd /home/lby/GitHub/ServerFactory
./scripts/start_server.sh
```

The script uses `/home/lby/miniforge3/envs/vllm16/bin/python`, binds `0.0.0.0:8866`, and writes logs to `logs/YYYY-MM-DD.log`.

Service management commands do not require arguments:

```bash
./scripts/status_server.sh
./scripts/tail_server_log.sh
./scripts/restart_server.sh
./scripts/stop_server.sh
```

Token auth uses the built-in default token `serverfactory-token`:

```bash
./scripts/start_server.sh
curl -H 'Authorization: Bearer serverfactory-token' http://127.0.0.1:8866/v1/models
```

Help and API discovery:

- Browser help page: `http://127.0.0.1:8866/help`
- Machine-readable help: `GET /v1/help`
- OpenAPI schema: `GET /openapi.json`
- Swagger UI: `http://127.0.0.1:8866/docs`

Copyable downstream clients:

- [clients/voxcpm2-tts.py](clients/voxcpm2-tts.py)
- [clients/indextts2.py](clients/indextts2.py)
- [clients/sam3-image.py](clients/sam3-image.py)
- [clients/comfyui-workflow.py](clients/comfyui-workflow.py)
- [clients/zimage-t2i.py](clients/zimage-t2i.py)
- [clients/zimage-i2i.py](clients/zimage-i2i.py)
- [clients/ltx23-video.py](clients/ltx23-video.py)

SSH tunnel from another machine:

```bash
ssh -L 8866:127.0.0.1:8866 user@server
curl http://127.0.0.1:8866/health
```

LAN binding should set `host: 0.0.0.0` and a non-empty `api_token` in config.

## API

下游调用方使用说明见：[docs/downstream-api-usage.md](docs/downstream-api-usage.md)。

List models:

```bash
curl -H 'Authorization: Bearer serverfactory-token' http://127.0.0.1:8866/v1/models
```

Load or preflight a model:

```bash
curl -X POST \
  -H 'Authorization: Bearer serverfactory-token' \
  http://127.0.0.1:8866/v1/models/voxcpm2-tts/load
```

`voxcpm2-tts`, `faster-whisper-large-v3`, `sam3-image`, and `indextts2` preload local weights or workers. `zimage-t2i`, `zimage-i2i`, `ltx23-video`, and `comfyui-workflow` start or check the fixed ComfyUI backend; ComfyUI loads the actual model weights when the workflow runs.

Unload a model:

```bash
curl -X POST \
  -H 'Authorization: Bearer serverfactory-token' \
  http://127.0.0.1:8866/v1/models/zimage-t2i/unload
```

VoxCPM2 TTS:

```bash
python clients/voxcpm2-tts.py \
  --base-url http://127.0.0.1:8866 \
  --text '到！这是 ServerFactory 的语音合成测试。' \
  --output tts.wav
```

IndexTTS2 TTS:

```bash
python clients/indextts2.py \
  --base-url http://127.0.0.1:8866 \
  --text '到！这是 ServerFactory 的 IndexTTS2 语音合成测试。' \
  --prompt-wav /path/to/reference.wav \
  --output indextts2.wav
```

SAM3 image segmentation:

```bash
python clients/sam3-image.py \
  --base-url http://127.0.0.1:8866 \
  --image input.png \
  --prompt 'person on the right' \
  --output-dir sam3-masks
```

ZImage text-to-image:

```bash
python clients/zimage-t2i.py \
  --base-url http://127.0.0.1:8866 \
  --prompt 'YOUR CONTEXT: You are a Japanese anime background artist. YOUR DRAWING: A quiet mountain shrine at dusk, no people are present.' \
  --width 768 \
  --height 432 \
  --seed 20260515 \
  --output-dir zimage-outputs
```

ZImage image-to-image:

```bash
python clients/zimage-i2i.py \
  --base-url http://127.0.0.1:8866 \
  --image input.png \
  --prompt 'Keep the original composition, change the scene to a rainy night anime look.' \
  --denoise 0.45 \
  --seed 20260516 \
  --output-dir zimage-i2i-outputs
```

The `zimage-i2i` client uploads the image bytes with `multipart/form-data`; it does not send local file paths to the server.

LTX2.3 video generation:

```bash
python clients/ltx23-video.py \
  --base-url http://127.0.0.1:8866 \
  --prompt 'A cinematic camera move through a quiet mountain shrine at dusk.' \
  --seconds 3 \
  --fps 30 \
  --width 960 \
  --height 544 \
  --seed 20260515 \
  --output-dir ltx23-outputs
```

LTX2.3 image-conditioned video generation uploads image bytes; it does not send
local file paths to the server:

```bash
python clients/ltx23-video.py \
  --base-url http://127.0.0.1:8866 \
  --prompt 'A cinematic camera move from the first image toward the second image.' \
  --image start.png \
  --image end.png \
  --image-frames 0,88 \
  --image-strengths 1.0,0.75 \
  --frames 89 \
  --fps 30 \
  --output-dir ltx23-i2v-outputs
```

For multi-keyframe LTX2.3 requests, ServerFactory applies the same keyframes in
both the base latent generation stage and the latent upsample/refine stage.

ComfyUI workflow:

```bash
python clients/comfyui-workflow.py \
  --base-url http://127.0.0.1:8866 \
  --workflow workflow_api.json \
  --output-dir comfyui-outputs
```

ASR:

```bash
curl -X POST http://127.0.0.1:8866/v1/audio/transcriptions \
  -H 'Authorization: Bearer serverfactory-token' \
  -F model=faster-whisper-large-v3 \
  -F language=zh \
  -F file=@sample.wav
```
