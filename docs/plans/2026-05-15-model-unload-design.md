# Model Unload Design

## Goal

Add one unload mechanism for every ServerFactory model provider.

## Semantics

ServerFactory has two kinds of providers:

- In-process local providers, such as `voxcpm2-tts`, `faster-whisper-large-v3`, and `sam3-image`.
- External backend providers, such as `zimage-t2i` and `comfyui-workflow`, whose model weights live in the fixed ComfyUI server.

For in-process providers, `unload()` drops the provider's loaded model reference and asks Python/CUDA to release memory.

For ComfyUI-backed providers, `unload()` does not unload a per-model object inside ServerFactory. It calls ComfyUI `/free` with:

```json
{"unload_models": true, "free_memory": true}
```

Because the project uses one fixed ComfyUI backend at `http://127.0.0.1:8188`, unloading any ComfyUI-backed model releases the shared ComfyUI model cache. This is intentional because GPU memory cannot support multiple ComfyUI model stacks.

## API

Unload one model:

```text
POST /v1/models/{model}/unload
```

Unload all registered models:

```text
POST /v1/models/unload
```

Both endpoints require the existing bearer token.

## Response Shape

Single model:

```json
{
  "model": "zimage-t2i",
  "unload": {
    "ok": true,
    "loaded_before": true,
    "loaded_after": false,
    "backend": "comfyui",
    "action": "free_memory"
  }
}
```

All models:

```json
{
  "object": "list",
  "data": [
    {
      "model": "zimage-t2i",
      "unload": {
        "ok": true
      }
    }
  ]
}
```

## Provider Contract

`ProviderBase` exposes a default no-op `unload()` so future providers inherit a safe behavior.

Providers with loaded Python objects override it and clear their own fields.

ComfyUI-backed providers share one helper for calling `/free`, so `zimage-t2i`, `comfyui-workflow`, and future `ltx23-video` keep the same behavior.
