# ComfyUI Workflow API Implementation Plan

> **Execution:** REQUIRED SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Add a generic ComfyUI workflow gateway to ServerFactory with a copyable downstream client.

**Architecture:** ServerFactory registers a `comfyui-workflow` provider that talks to the existing Windows portable ComfyUI service. The provider submits ComfyUI API workflow JSON to `/prompt`, waits on `/history/{prompt_id}`, fetches generated artifacts via `/view`, and returns output metadata plus optional base64 file contents through a new `/v1/comfyui/workflows` endpoint.

**Tech Stack:** Python 3.12, FastAPI multipart forms, pytest, stdlib urllib/subprocess, existing PowerShell bridge scripts in `/home/lby/GitHub/NovelToAnime/server/comfyui/scripts`.

---

### Task 1: Config

**Files:**
- Modify: `serverfactory/config.py`
- Modify: `config.example.yaml`
- Test: `tests/test_config.py`

**Step 1: Write the failing test**

Assert default config has:

```python
settings.models.comfyui_workflow.server == "http://127.0.0.1:8188"
settings.models.comfyui_workflow.windows_bridge is True
settings.models.comfyui_workflow.scripts_root == Path("/home/lby/GitHub/NovelToAnime/server/comfyui/scripts")
settings.models.comfyui_workflow.input_root == Path("/mnt/d/StableDiffusion/ComfyUI_windows_portable_nvidia/ComfyUI/input")
settings.models.comfyui_workflow.timeout == 7200.0
settings.models.comfyui_workflow.poll_interval == 1.0
```

Add YAML override coverage for all fields.

**Step 2: Run test to verify it fails**

Run: `conda run -n vllm16 python -m pytest tests/test_config.py -q`

Expected: FAIL because `comfyui_workflow` config does not exist.

**Step 3: Write minimal implementation**

Add `ComfyUIWorkflowConfig`, wire it into `ModelsConfig`, and add `_apply_comfyui_workflow(...)`.

**Step 4: Run test to verify it passes**

Run: `conda run -n vllm16 python -m pytest tests/test_config.py -q`

Expected: PASS.

**Step 5: Commit**

```bash
git add serverfactory/config.py config.example.yaml tests/test_config.py
git commit -m "feat: add comfyui workflow config"
```

### Task 2: Provider

**Files:**
- Create: `serverfactory/providers/comfyui_workflow.py`
- Test: `tests/test_comfyui_workflow_provider.py`

**Step 1: Write the failing test**

Create a fake client with:

```python
queue_prompt(prompt) -> "prompt-1"
wait(prompt_id, timeout, poll_interval) -> {"status": {"status_str": "success"}, "outputs": {...}}
fetch(item) -> b"image-bytes"
```

Assert `ComfyUIWorkflowProvider.run_workflow(...)`:

- loads a workflow wrapper shaped like `{"prompt": {...}}`
- stages external `LoadImage` input files into `input_root`
- queues prompt and waits for history
- returns prompt id, status, staged input rows, and output rows with base64 contents

**Step 2: Run test to verify it fails**

Run: `conda run -n vllm16 python -m pytest tests/test_comfyui_workflow_provider.py -q`

Expected: FAIL because provider file does not exist.

**Step 3: Write minimal implementation**

Implement:

- `ComfyUIWorkflowProvider`
- `ComfyUIClient`
- workflow loading
- external `LoadImage` / `LoadAudio` staging
- history output iteration
- optional output file fetching and base64 encoding

**Step 4: Run test to verify it passes**

Run: `conda run -n vllm16 python -m pytest tests/test_comfyui_workflow_provider.py -q`

Expected: PASS.

**Step 5: Commit**

```bash
git add serverfactory/providers/comfyui_workflow.py tests/test_comfyui_workflow_provider.py
git commit -m "feat: add comfyui workflow provider"
```

### Task 3: API Wiring

**Files:**
- Modify: `serverfactory/main.py`
- Modify: `serverfactory/api.py`
- Modify: `tests/test_app_factory.py`
- Modify: `tests/test_api.py`

**Step 1: Write the failing test**

Add fake workflow provider and call:

```text
POST /v1/comfyui/workflows
```

with multipart fields:

- `model=comfyui-workflow`
- `workflow=@workflow.json`
- `return_files=true`

Assert response JSON contains model, prompt id, status, staged inputs, and outputs.

Also assert default registry includes `comfyui-workflow`.

**Step 2: Run test to verify it fails**

Run: `conda run -n vllm16 python -m pytest tests/test_app_factory.py tests/test_api.py -q`

Expected: FAIL because route and registry entry do not exist.

**Step 3: Write minimal implementation**

Register `ComfyUIWorkflowProvider` and add endpoint:

```python
@app.post("/v1/comfyui/workflows")
```

The endpoint should:

- require bearer auth
- require provider modality `workflow`
- pass workflow bytes, filename, optional base dir, return_files, and timeout to provider
- return provider JSON directly

**Step 4: Run test to verify it passes**

Run: `conda run -n vllm16 python -m pytest tests/test_app_factory.py tests/test_api.py -q`

Expected: PASS.

**Step 5: Commit**

```bash
git add serverfactory/main.py serverfactory/api.py tests/test_app_factory.py tests/test_api.py
git commit -m "feat: add comfyui workflow api"
```

### Task 4: Downstream Client and Docs

**Files:**
- Create: `clients/comfyui-workflow.py`
- Test: `tests/test_comfyui_workflow_client.py`
- Modify: `README.md`
- Modify: `docs/downstream-api-usage.md`

**Step 1: Write the failing test**

Load `clients/comfyui-workflow.py` with `importlib`. Assert `run_workflow(...)`:

- sends multipart request to `/v1/comfyui/workflows`
- includes `Authorization: Bearer serverfactory-token`
- writes returned base64 outputs to output dir
- writes `run_manifest.json`
- returns parsed response

Add CLI parsing coverage for `--workflow`, `--output-dir`, `--base-url`, `--token`, `--workflow-base-dir`, `--no-return-files`, and `--timeout`.

**Step 2: Run test to verify it fails**

Run: `conda run -n vllm16 python -m pytest tests/test_comfyui_workflow_client.py -q`

Expected: FAIL because client file does not exist.

**Step 3: Write minimal implementation**

Implement a standalone stdlib client using `urllib.request`.

**Step 4: Run test to verify it passes**

Run: `conda run -n vllm16 python -m pytest tests/test_comfyui_workflow_client.py -q`

Expected: PASS.

**Step 5: Commit**

```bash
git add clients/comfyui-workflow.py tests/test_comfyui_workflow_client.py README.md docs/downstream-api-usage.md
git commit -m "feat: add comfyui workflow downstream client"
```

### Task 5: Verification

**Files:**
- No new files.

**Step 1: Run full test suite**

Run: `conda run -n vllm16 python -m pytest -v`

Expected: all tests pass.

**Step 2: Check client help**

Run: `python clients/comfyui-workflow.py --help`

Expected: CLI help prints workflow, output-dir, base-url, token, workflow-base-dir, return-files, and timeout options.

**Step 3: Check ComfyUI bridge script paths**

Run:

```bash
test -f /home/lby/GitHub/NovelToAnime/server/comfyui/scripts/windows_comfyui_request.ps1
test -f /home/lby/GitHub/NovelToAnime/server/comfyui/scripts/windows_comfyui_fetch_file.ps1
```

Expected: both files exist.

**Step 4: Optional real workflow smoke**

Run only if Windows ComfyUI is already started:

```bash
python clients/comfyui-workflow.py \
  --workflow /home/lby/GitHub/NovelToAnime/server/comfyui/zimage/workflows/zimage_t2i_no_lora_api.json \
  --output-dir /tmp/serverfactory-comfyui-smoke \
  --timeout 7200
```
