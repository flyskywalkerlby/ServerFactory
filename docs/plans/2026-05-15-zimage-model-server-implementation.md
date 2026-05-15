# ZImage Model Server Implementation Plan

> **Execution:** REQUIRED SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Build `zimage-t2i` as a model-level image generation server backed by the fixed ComfyUI server.

**Architecture:** Add a dedicated config dataclass and provider for ZImage. The provider patches the existing NovelToAnime ZImage no-LoRA workflow and reuses the existing ComfyUI client for queue, history polling, and output fetch.

**Tech Stack:** FastAPI, pytest, stdlib JSON/multipart clients, existing ComfyUI PowerShell bridge.

---

### Task 1: Configuration

**Files:**
- Modify: `serverfactory/config.py`
- Modify: `config.example.yaml`
- Modify: `tests/test_config.py`

**Steps:**
1. Write failing tests for default and YAML-overridden `zimage_t2i` config.
2. Run `conda run -n vllm16 python -m pytest tests/test_config.py -q` and verify failure.
3. Add `ZImageT2IConfig` with fixed ComfyUI connection defaults and the base workflow path.
4. Add YAML parsing for `models.zimage_t2i`.
5. Run config tests and commit.

### Task 2: Provider

**Files:**
- Create: `serverfactory/providers/zimage_t2i.py`
- Create: `tests/test_zimage_t2i_provider.py`

**Steps:**
1. Write failing provider tests for workflow patching, ComfyUI submission, output base64 handling, and health metadata.
2. Run provider tests and verify failure because provider is missing.
3. Implement `ZImageT2IProvider.generate_image(...)`.
4. Reuse `ComfyUIClient` and ComfyUI history output parsing.
5. Run provider tests and commit.

### Task 3: API

**Files:**
- Modify: `serverfactory/api.py`
- Modify: `serverfactory/main.py`
- Modify: `tests/test_api.py`
- Modify: `tests/test_app_factory.py`

**Steps:**
1. Write failing tests for `POST /v1/images/generations`.
2. Run API tests and verify failure.
3. Add request handling, model modality check for `image-generation`, and provider registration.
4. Run API/app tests and commit.

### Task 4: Downstream Client

**Files:**
- Create: `clients/zimage-t2i.py`
- Create: `tests/test_zimage_t2i_client.py`

**Steps:**
1. Write failing client tests for multipart form construction and output file writing.
2. Run client tests and verify failure.
3. Implement stdlib-only copyable client.
4. Run client tests and commit.

### Task 5: Docs And Real Smoke

**Files:**
- Modify: `README.md`
- Modify: `docs/downstream-api-usage.md`

**Steps:**
1. Document `zimage-t2i`, `/v1/images/generations`, runtime environment, and client usage.
2. Start or verify fixed ComfyUI `8188`.
3. Start ServerFactory locally if needed.
4. Run `clients/zimage-t2i.py` against ServerFactory with a smoke prompt.
5. Run `conda run -n vllm16 python -m pytest -v` and commit docs if not already committed.
