# Model Unload Implementation Plan

> **Execution:** REQUIRED SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Add authenticated unload endpoints and provider-level unload behavior for local and ComfyUI-backed models.

**Architecture:** Add a default `ProviderBase.unload()` method. Override it in local providers to clear model references and CUDA cache. Add a ComfyUI `/free` helper and use it from ComfyUI-backed providers. Expose unload endpoints from FastAPI.

**Tech Stack:** FastAPI, pytest, stdlib subprocess/urllib, existing PowerShell bridge.

---

### Task 1: Provider Base And Local Providers

**Files:**
- Modify: `serverfactory/providers/base.py`
- Modify: `serverfactory/providers/voxcpm2.py`
- Modify: `serverfactory/providers/faster_whisper.py`
- Modify: `serverfactory/providers/sam3_image.py`
- Modify: `serverfactory/providers/indextts2.py`
- Test: `tests/test_provider_unload.py`

**Step 1: Write failing tests**

Add tests that load fake models/processors, call `unload()`, and assert `loaded_before`, `loaded_after`, and internal references are cleared.

**Step 2: Run failing tests**

Run:

```bash
conda run -n vllm16 python -m pytest tests/test_provider_unload.py -q
```

Expected: fail because `unload` either does not exist or does not clear references.

**Step 3: Implement local unload**

Add default base behavior and provider overrides.

**Step 4: Run tests**

Run the same pytest command and verify pass.

**Step 5: Commit**

```bash
git add serverfactory/providers tests/test_provider_unload.py
git commit -m "feat: add local provider unload"
```

### Task 2: ComfyUI-Backed Providers

**Files:**
- Modify: `serverfactory/providers/comfyui_workflow.py`
- Modify: `serverfactory/providers/zimage_t2i.py`
- Test: `tests/test_provider_unload.py`

**Step 1: Write failing tests**

Add tests that monkeypatch the ComfyUI client/free call and assert `comfyui-workflow` and `zimage-t2i` call shared ComfyUI free behavior.

**Step 2: Run failing tests**

Run:

```bash
conda run -n vllm16 python -m pytest tests/test_provider_unload.py -q
```

Expected: fail because ComfyUI providers do not unload.

**Step 3: Implement ComfyUI free**

Add `ComfyUIClient.free_memory()` and call it from provider `unload()`.

**Step 4: Run tests**

Run the same pytest command and verify pass.

**Step 5: Commit**

```bash
git add serverfactory/providers tests/test_provider_unload.py
git commit -m "feat: add comfyui provider unload"
```

### Task 3: API Endpoints

**Files:**
- Modify: `serverfactory/api.py`
- Test: `tests/test_api.py`

**Step 1: Write failing API tests**

Add tests for:

- `POST /v1/models/{model}/unload`
- `POST /v1/models/unload`

**Step 2: Run failing tests**

Run:

```bash
conda run -n vllm16 python -m pytest tests/test_api.py -q
```

Expected: fail with 404.

**Step 3: Implement endpoints**

Wire the endpoints to `provider.unload()`.

**Step 4: Run API tests**

Run the same pytest command and verify pass.

**Step 5: Commit**

```bash
git add serverfactory/api.py tests/test_api.py
git commit -m "feat: expose model unload api"
```

### Task 4: Docs And Runtime Verification

**Files:**
- Modify: `README.md`
- Modify: `docs/downstream-api-usage.md`

**Step 1: Document usage**

Add curl examples and clarify ComfyUI shared-cache behavior.

**Step 2: Run full tests**

Run:

```bash
conda run -n vllm16 python -m pytest -v
```

**Step 3: Restart ServerFactory**

Restart the running API on `0.0.0.0:8000` so the new endpoints are available.

**Step 4: Smoke test unload**

Run:

```bash
curl -X POST -H 'Authorization: Bearer serverfactory-token' \
  http://127.0.0.1:8000/v1/models/zimage-t2i/unload
```

**Step 5: Commit docs**

```bash
git add README.md docs/downstream-api-usage.md
git commit -m "docs: document model unload api"
```
