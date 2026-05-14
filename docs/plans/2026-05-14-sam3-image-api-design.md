# SAM3 Image API Design

Date: 2026-05-14

## Goal

Add SAM3 static image segmentation to ServerFactory as an API-callable local model. The first release supports one image and one text prompt per request, returning structured detection and mask results.

## Model

- Model id: `sam3-image`
- Modality: `vision`
- Backend: `sam3`
- Checkpoint: `/mnt/d/Novel2Anime/models/image/segmentation/sam3/sam3.pt`
- Upstream root: `/home/lby/GitHub/model_exploration/sam3/_upstream`
- Runtime environment: current ServerFactory Python environment, expected to be `vllm16`
- Static image entry point:
  - `sam3.model_builder.build_sam3_image_model`
  - `sam3.model.sam3_image_processor.Sam3Processor`

This release intentionally uses `sam3.pt`, not `sam3.1_multiplex.pt`. The exploration notes show `sam3.pt` is the correct static image checkpoint; `sam3.1_multiplex.pt` is for multiplex video/tracking workflows.

## API Shape

Add a new endpoint:

```text
POST /v1/images/segments
Content-Type: multipart/form-data
Authorization: Bearer serverfactory-token
```

Form fields:

| Field | Required | Type | Description |
|---|---:|---|---|
| `model` | yes | string | `sam3-image` |
| `file` | yes | file | Input image, normally PNG or JPG |
| `prompt` | yes | string | Text concept prompt, for example `doctor` or `person on the right` |
| `confidence_threshold` | no | number | Override model default confidence threshold |

Response:

```json
{
  "model": "sam3-image",
  "prompt": "doctor",
  "width": 1024,
  "height": 768,
  "count": 1,
  "segments": [
    {
      "index": 0,
      "score": 0.921875,
      "box": [512.8, 28.1, 933.4, 721.5],
      "mask_png_base64": "..."
    }
  ]
}
```

Each mask is encoded as a single-channel PNG and base64 encoded inside the JSON response. This keeps the first client simple: one request returns all useful metadata and masks without writing server-side result files.

## Provider Design

Add `Sam3ImageProvider` under `serverfactory/providers/sam3_image.py`.

Provider behavior:

- Lazy-loads SAM3 on first request.
- Inserts `upstream_root` into `sys.path` before importing the upstream package.
- Uses `torch.autocast(device_type="cuda", dtype=torch.bfloat16)` when running on CUDA, matching the exploration script.
- Keeps a per-provider lock because GPU inference and model state should be serialized first.
- Converts uploaded image bytes to RGB PIL image.
- Calls:

```python
state = processor.set_image(image)
state = processor.set_text_prompt(prompt=prompt, state=state)
```

- Extracts `masks`, `boxes`, and `scores`.
- Returns mask PNG bytes encoded by the API response model.

The provider accepts test injection for:

- fake processor
- fake processor loader
- fake autocast context

This keeps unit tests independent of GPU, the 3.3 GB checkpoint, and upstream SAM3 imports.

## Config

Extend `serverfactory.config` and `config.example.yaml`:

```yaml
sam3_image:
  checkpoint: /mnt/d/Novel2Anime/models/image/segmentation/sam3/sam3.pt
  upstream_root: /home/lby/GitHub/model_exploration/sam3/_upstream
  device: cuda
  resolution: 1008
  confidence_threshold: 0.35
  use_autocast: true
```

## Client

Add one model-specific downstream client:

```text
clients/sam3-image.py
```

Example:

```bash
python clients/sam3-image.py \
  --base-url http://127.0.0.1:8000 \
  --image input.png \
  --prompt 'person on the right' \
  --output-dir masks
```

The client should:

- send multipart form data with the default token
- print count, scores, and boxes
- write each returned base64 PNG mask to `output-dir/mask_XX.png`

## Non-Goals

- No video API in this release.
- No `sam3.1_multiplex.pt` support in this release.
- No batch manifest API in this release.
- No overlay image generation in this release.
- No prompt template library in this release.

## Later Extensions

- Batch images and prompts.
- Optional overlay PNG output.
- Video/tracking endpoint backed by `sam3.1_multiplex.pt`.
- Server-side result file persistence for larger workflows.
