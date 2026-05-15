# ComfyUI Workflow API Design

Date: 2026-05-15

## Goal

Add ComfyUI as an API-callable backend in ServerFactory. The first release supports submitting a ComfyUI API workflow JSON, waiting for it to finish, fetching output files, and returning a structured JSON response to downstream clients.

## Existing ComfyUI Server

The existing ComfyUI integration lives at:

```text
/home/lby/GitHub/NovelToAnime/server/comfyui
```

Observed runtime:

- Windows portable ComfyUI root: `D:\StableDiffusion\ComfyUI_windows_portable_nvidia`
- Default HTTP address: `http://127.0.0.1:8188`
- WSL access should prefer the existing PowerShell bridge because direct WSL HTTP access can be unstable.
- Request scripts:
  - `scripts/windows_comfyui_request.ps1`
  - `scripts/windows_comfyui_fetch_file.ps1`
- Generic runner reference:
  - `scripts/run_workflow.py`

The core ComfyUI flow is:

```text
POST /prompt -> prompt_id
GET /history/{prompt_id} -> wait until result exists
GET /view?filename=...&subfolder=...&type=... -> fetch artifact bytes
```

## Scope

First release model:

- Model id: `comfyui-workflow`
- Modality: `workflow`
- Backend: `comfyui`

This is intentionally a generic workflow gateway. It does not yet expose dedicated `zimage` or `ltx2_3` high-level parameter APIs.

Why:

- ZImage and inpaint workflows can already run through the generic workflow route.
- LTX2.3 has a special `prepare.py + submit.py` path and output resolver; it should be wrapped separately after the base ComfyUI gateway is stable.

## API Shape

Add endpoint:

```text
POST /v1/comfyui/workflows
Content-Type: multipart/form-data
Authorization: Bearer serverfactory-token
```

Form fields:

| Field | Required | Type | Description |
|---|---:|---|---|
| `model` | yes | string | `comfyui-workflow` |
| `workflow` | yes | file | ComfyUI API workflow JSON |
| `workflow_base_dir` | no | string | Server-local directory used to resolve relative `LoadImage` / `LoadAudio` paths |
| `return_files` | no | boolean | If true, include output file bytes as base64 |
| `timeout` | no | number | Override wait timeout seconds |

Response:

```json
{
  "model": "comfyui-workflow",
  "prompt_id": "abc",
  "status": {"status_str": "success"},
  "staged_inputs": [
    {
      "node_id": "12",
      "field": "image",
      "source": "/path/input.png",
      "staged": "input.png"
    }
  ],
  "outputs": [
    {
      "node_id": "22",
      "kind": "images",
      "filename": "ComfyUI_00001_.png",
      "subfolder": "",
      "type": "output",
      "size_bytes": 12345,
      "content_base64": "..."
    }
  ]
}
```

If `return_files=false`, outputs still include metadata but omit `content_base64` and `size_bytes`.

## Provider Design

Add `ComfyUIWorkflowProvider` under:

```text
serverfactory/providers/comfyui_workflow.py
```

Provider responsibilities:

- Load workflow JSON bytes.
- Accept both raw API workflow JSON and wrappers shaped like `{"prompt": {...}}`.
- Stage external `LoadImage` / `LoadAudio` inputs into the configured ComfyUI input directory.
- Queue prompt through ComfyUI.
- Poll history until complete.
- Extract files from history outputs (`images`, `gifs`, `videos`, `audio`).
- Fetch output bytes through `/view` using either:
  - direct HTTP
  - Windows PowerShell bridge
- Return structured JSON-safe data.

Config:

```yaml
comfyui_workflow:
  server: http://127.0.0.1:8188
  windows_bridge: true
  scripts_root: /home/lby/GitHub/NovelToAnime/server/comfyui/scripts
  input_root: /mnt/d/StableDiffusion/ComfyUI_windows_portable_nvidia/ComfyUI/input
  timeout: 7200
  poll_interval: 1
```

The provider should support test injection for a fake Comfy client so unit tests do not require a running Windows ComfyUI.

## Client

Add one copyable client:

```text
clients/comfyui-workflow.py
```

Example:

```bash
python clients/comfyui-workflow.py \
  --base-url http://127.0.0.1:8866 \
  --workflow workflow_api.json \
  --output-dir comfyui-output
```

The client should:

- send multipart form data to ServerFactory
- use default token `serverfactory-token`
- write returned output files to `output-dir`
- write `run_manifest.json` with the full response

## Non-Goals

- No dedicated ZImage parameter API in this release.
- No dedicated LTX2.3 prepare/submit API in this release.
- No ComfyUI process start/stop API in this release.
- No streaming progress API in this release.

## Later Extensions

- `zimage-t2i` API that patches known ZImage workflow slots.
- `zimage-inpaint` API that accepts base image, mask, prompt, denoise, and LoRA list.
- `ltx2.3-video` API backed by the existing `ltx2_3/prepare.py` and `submit.py`.
- Optional async job API for very long video workflows.
