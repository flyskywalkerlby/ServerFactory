# SAM3 Image API Implementation Plan

> **Execution:** REQUIRED SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Add API-callable SAM3 static image segmentation with a copyable downstream client.

**Architecture:** Register a new `sam3-image` vision provider in the existing ServerFactory model registry. Add a multipart `/v1/images/segments` endpoint that accepts an image file plus a text prompt and returns boxes, scores, and base64 PNG masks. The provider runs in-process in the current `vllm16` runtime and lazy-loads the upstream SAM3 image processor.

**Tech Stack:** Python 3.12, FastAPI, Pydantic, pytest, stdlib urllib client, Pillow, torch, SAM3 upstream code from `../model_exploration/sam3/_upstream`.

---

### Task 1: Config

**Files:**
- Modify: `serverfactory/config.py`
- Modify: `config.example.yaml`
- Test: `tests/test_config.py`

**Step 1: Write the failing test**

Add assertions that `load_config(None).models.sam3_image` has:

```python
checkpoint == Path("/mnt/d/Novel2Anime/models/image/segmentation/sam3/sam3.pt")
upstream_root == Path("/home/lby/GitHub/model_exploration/sam3/_upstream")
device == "cuda"
resolution == 1008
confidence_threshold == 0.35
use_autocast is True
```

Also add YAML override coverage for all fields.

**Step 2: Run test to verify it fails**

Run: `python -m pytest tests/test_config.py -q`

Expected: FAIL because `sam3_image` does not exist.

**Step 3: Write minimal implementation**

Add `Sam3ImageConfig`, wire it into `ModelsConfig`, and add `_apply_sam3_image(...)`.

**Step 4: Run test to verify it passes**

Run: `python -m pytest tests/test_config.py -q`

Expected: PASS.

**Step 5: Commit**

```bash
git add serverfactory/config.py config.example.yaml tests/test_config.py
git commit -m "feat: add sam3 image config"
```

### Task 2: Provider

**Files:**
- Create: `serverfactory/providers/sam3_image.py`
- Test: `tests/test_sam3_image_provider.py`

**Step 1: Write the failing test**

Create a fake processor with:

```python
set_image(image) -> {"image": image}
set_text_prompt(prompt, state) -> {"masks": fake_masks, "boxes": fake_boxes, "scores": fake_scores}
```

Assert `Sam3ImageProvider.segment_image(...)` returns:

```python
{
  "width": 2,
  "height": 2,
  "count": 1,
  "segments": [
    {
      "index": 0,
      "score": 0.875,
      "box": [0.0, 0.0, 1.0, 1.0],
      "mask_png": <PNG bytes>
    }
  ]
}
```

Also assert metadata id is `sam3-image`, modality is `vision`, and injected loader is lazy.

**Step 2: Run test to verify it fails**

Run: `python -m pytest tests/test_sam3_image_provider.py -q`

Expected: FAIL because provider file does not exist.

**Step 3: Write minimal implementation**

Implement:

- `Sam3ImageProvider`
- `segment_image(image_bytes, prompt, confidence_threshold=None)`
- lazy `_load_processor()`
- upstream path insertion
- optional CUDA autocast
- mask tensor to PNG bytes

**Step 4: Run test to verify it passes**

Run: `python -m pytest tests/test_sam3_image_provider.py -q`

Expected: PASS.

**Step 5: Commit**

```bash
git add serverfactory/providers/sam3_image.py tests/test_sam3_image_provider.py
git commit -m "feat: add sam3 image provider"
```

### Task 3: API Wiring

**Files:**
- Modify: `serverfactory/main.py`
- Modify: `serverfactory/api.py`
- Modify: `tests/test_app_factory.py`
- Modify: `tests/test_api.py`

**Step 1: Write the failing test**

Add a fake vision provider and call:

```text
POST /v1/images/segments
```

with multipart fields:

- `model=sam3-image`
- `prompt=doctor`
- `file=@image.png`

Assert response JSON includes model, prompt, image size, count, boxes, scores, and base64 encoded mask PNG strings.

Also assert default registry includes `sam3-image`.

**Step 2: Run test to verify it fails**

Run: `python -m pytest tests/test_app_factory.py tests/test_api.py -q`

Expected: FAIL because route and registry entry do not exist.

**Step 3: Write minimal implementation**

Register `Sam3ImageProvider` and add endpoint:

```python
@app.post("/v1/images/segments")
```

The endpoint should:

- require bearer auth
- require provider modality `vision`
- call `segment_image(...)`
- base64 encode `mask_png`
- return JSON

**Step 4: Run test to verify it passes**

Run: `python -m pytest tests/test_app_factory.py tests/test_api.py -q`

Expected: PASS.

**Step 5: Commit**

```bash
git add serverfactory/main.py serverfactory/api.py tests/test_app_factory.py tests/test_api.py
git commit -m "feat: add sam3 image segmentation api"
```

### Task 4: Downstream Client and Docs

**Files:**
- Create: `clients/sam3-image.py`
- Test: `tests/test_sam3_image_client.py`
- Modify: `README.md`
- Modify: `docs/downstream-api-usage.md`

**Step 1: Write the failing test**

Load `clients/sam3-image.py` with `importlib`. Assert `segment(...)`:

- sends a multipart request to `/v1/images/segments`
- includes `Authorization: Bearer serverfactory-token`
- writes returned base64 PNG masks to output dir
- returns parsed JSON

Add CLI parsing coverage for `--image`, `--prompt`, `--output-dir`, `--base-url`, `--token`, and `--confidence-threshold`.

**Step 2: Run test to verify it fails**

Run: `python -m pytest tests/test_sam3_image_client.py -q`

Expected: FAIL because client file does not exist.

**Step 3: Write minimal implementation**

Implement a standalone stdlib client using `urllib.request`.

**Step 4: Run test to verify it passes**

Run: `python -m pytest tests/test_sam3_image_client.py -q`

Expected: PASS.

**Step 5: Commit**

```bash
git add clients/sam3-image.py tests/test_sam3_image_client.py README.md docs/downstream-api-usage.md
git commit -m "feat: add sam3 image downstream client"
```

### Task 5: Verification

**Files:**
- No new files.

**Step 1: Run full test suite**

Run: `python -m pytest -v`

Expected: all tests pass.

**Step 2: Check client help**

Run: `python clients/sam3-image.py --help`

Expected: CLI help prints image, prompt, output-dir, base-url, token, and confidence-threshold options.

**Step 3: Check SAM3 import in vllm16**

Run:

```bash
PYTHONPATH=../model_exploration/sam3/_upstream conda run -n vllm16 python -c "from sam3.model_builder import build_sam3_image_model; from sam3.model.sam3_image_processor import Sam3Processor; print('sam3 ok')"
```

Expected: exits 0 and prints `sam3 ok`.

**Step 4: Optional real-model smoke**

Run only if GPU memory is acceptable:

```bash
python -m serverfactory.main
python clients/sam3-image.py \
  --base-url http://127.0.0.1:8000 \
  --image /path/to/image.png \
  --prompt 'doctor' \
  --output-dir /tmp/sam3-masks
```
