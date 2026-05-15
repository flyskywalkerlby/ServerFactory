# LTX23 Model Server Design

## Goal

Add LTX2.3 as a first-class ServerFactory model server. The model ID is `ltx23-video`.

## Model Semantics

`ltx23-video` is the same level of model server as `zimage-t2i`, `sam3-image`, and `voxcpm2-tts`.

It is not a template endpoint. It is a video-generation provider whose backend execution uses the fixed ComfyUI server at:

```text
http://127.0.0.1:8188
```

There is only one ComfyUI server. Do not add per-model ComfyUI ports.

## Source Of Truth

Use the validated NovelToAnime LTX2.3 implementation:

```text
/home/lby/GitHub/NovelToAnime/server/comfyui/ltx2_3/workflow.py
/home/lby/GitHub/NovelToAnime/server/comfyui/ltx2_3/workflows/ltx23_aio_low_vram_api.json
```

Do not hand-patch a second LTX graph by duplicating node logic in ServerFactory.

## API

Expose:

```text
POST /v1/videos/generations
```

The request passes `model=ltx23-video` and task parameters:

- `positive_prompt`
- `negative_prompt`
- `seconds` or `frames`
- `fps`
- `width`
- `height`
- `seed`
- `steps`
- optional image conditioning payload later
- optional audio payload later

First implementation scope supports prompt-only video generation. Image/audio conditioning remains future work.

## Data Flow

```text
downstream
  -> POST /v1/videos/generations model=ltx23-video
  -> LTX23VideoProvider
  -> load base workflow
  -> build_ltx_workflow(...)
  -> submit workflow to fixed ComfyUI :8188
  -> poll history
  -> fetch output mp4/workflow artifacts
  -> return JSON with video output metadata/base64
```

## Output

Return JSON:

```json
{
  "model": "ltx23-video",
  "prompt_id": "prompt-1",
  "status": {"status_str": "success"},
  "parameters": {
    "positive_prompt": "...",
    "frames": 89,
    "fps": 30.0,
    "width": 1280,
    "height": 720
  },
  "outputs": [
    {
      "kind": "gifs",
      "filename": "V001_00001.mp4",
      "type": "output",
      "size_bytes": 123456,
      "content_base64": "..."
    }
  ]
}
```

## Unload

`ltx23-video.unload()` uses the same ComfyUI `/free` behavior as `zimage-t2i` because all ComfyUI-backed model servers share the fixed `8188` cache.
