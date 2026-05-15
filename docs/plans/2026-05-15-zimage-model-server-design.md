# ZImage Model Server Design

## Goal

Add ZImage as a first-class ServerFactory model server, at the same level as `sam3-image`, `voxcpm2-tts`, and `indextts2`.

## Naming

The first supported ZImage model ID is `zimage-t2i`.

It is not a ComfyUI template endpoint. It is a model-level provider whose execution backend happens to be the fixed ComfyUI server at `http://127.0.0.1:8188`.

## Architecture

ServerFactory exposes one image generation endpoint:

```text
POST /v1/images/generations
```

The caller passes `model=zimage-t2i` plus task parameters such as prompt, size, seed, and output prefix. The provider loads the fixed ZImage no-LoRA ComfyUI API workflow from NovelToAnime, patches only the allowed task fields, submits the patched workflow to the fixed ComfyUI server, polls completion, fetches outputs, and returns a JSON payload with generated image file metadata and optional base64 content.

The existing raw workflow model remains available as `comfyui-workflow` for debugging and arbitrary ComfyUI API workflow execution.

## Data Flow

```text
downstream client
  -> POST /v1/images/generations model=zimage-t2i
  -> ZImageT2IProvider
  -> load base workflow zimage_t2i_no_lora_api.json
  -> patch prompt, negative_prompt, width, height, batch_size, seed, steps, cfg, denoise, filename_prefix
  -> ComfyUIClient
  -> fixed ComfyUI :8188
  -> fetch generated output
  -> JSON response
```

## First Scope

Support only the stable no-LoRA text-to-image workflow:

```text
/home/lby/GitHub/NovelToAnime/server/comfyui/zimage/workflows/zimage_t2i_no_lora_api.json
```

Do not implement ZImage LoRA, crop/stitch, inpaint, or multi-role flows in this first pass.

## API Parameters

Required:

- `model`: fixed value `zimage-t2i`
- `prompt`: final prompt text sent to ZImage

Optional:

- `negative_prompt`
- `width`
- `height`
- `seed`
- `steps`
- `cfg`
- `denoise`
- `batch_size`
- `filename_prefix`
- `return_files`
- `timeout`

## Response

The endpoint returns JSON:

```json
{
  "model": "zimage-t2i",
  "prompt_id": "prompt-1",
  "status": {"status_str": "success"},
  "parameters": {
    "prompt": "...",
    "width": 1280,
    "height": 720,
    "seed": 12345
  },
  "outputs": [
    {
      "node_id": "22",
      "kind": "images",
      "filename": "example_00001_.png",
      "subfolder": "",
      "type": "output",
      "size_bytes": 123456,
      "content_base64": "..."
    }
  ]
}
```

## Runtime Constraint

There is only one ComfyUI backend server. It uses the fixed port:

```text
http://127.0.0.1:8188
```

Do not add multi-port routing for ZImage, LTX23, or future ComfyUI-backed model providers.
