# LTX23 Model Server Implementation Plan

> **Execution:** REQUIRED SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Build `ltx23-video` as a model-level video generation server backed by fixed ComfyUI.

**Architecture:** Add config, provider, API endpoint, client, docs, and a real smoke run. The provider imports the NovelToAnime LTX2.3 builder instead of maintaining a duplicate node patcher.

**Tech Stack:** FastAPI, pytest, stdlib client, existing ComfyUI bridge, NovelToAnime LTX2.3 builder.

---

### Task 1: Config

**Files:**
- Modify: `serverfactory/config.py`
- Modify: `config.example.yaml`
- Modify: `tests/test_config.py`

**Steps:**
1. Add failing config tests for `models.ltx23_video`.
2. Run `conda run -n vllm16 python -m pytest tests/test_config.py -q` and verify failure.
3. Add `LTX23VideoConfig` and YAML parsing.
4. Run config tests and commit.

### Task 2: Provider

**Files:**
- Create: `serverfactory/providers/ltx23_video.py`
- Create: `tests/test_ltx23_video_provider.py`

**Steps:**
1. Add failing provider tests for frame math, workflow builder call, ComfyUI output fetch, unload.
2. Run provider tests and verify failure.
3. Implement provider using NovelToAnime `workflow.py`.
4. Run provider tests and commit.

### Task 3: API

**Files:**
- Modify: `serverfactory/api.py`
- Modify: `serverfactory/main.py`
- Modify: `tests/test_api.py`
- Modify: `tests/test_app_factory.py`

**Steps:**
1. Add failing tests for `POST /v1/videos/generations`.
2. Run API tests and verify failure.
3. Implement endpoint and default registry registration.
4. Run API/app tests and commit.

### Task 4: Client

**Files:**
- Create: `clients/ltx23-video.py`
- Create: `tests/test_ltx23_video_client.py`

**Steps:**
1. Add failing client tests for request encoding and output mp4 writing.
2. Run client tests and verify failure.
3. Implement copyable stdlib client.
4. Run client tests and commit.

### Task 5: Docs And Smoke

**Files:**
- Modify: `README.md`
- Modify: `docs/downstream-api-usage.md`

**Steps:**
1. Document model ID, endpoint, parameters, client use, unload behavior.
2. Restart ServerFactory on `0.0.0.0:8000`.
3. Run a low-cost prompt-only LTX23 smoke task.
4. Run full pytest.
5. Commit docs.
