# Local Audio API Gateway Implementation Plan

> **Execution:** REQUIRED SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Build a FastAPI server that exposes local VoxCPM2 TTS and faster-whisper ASR through stable HTTP APIs.

**Architecture:** The service is a small API gateway with config loading, bearer-token auth, a model registry, and provider adapters. Real model imports stay inside provider modules so tests can run without loading GPU models.

**Tech Stack:** Python 3.12, FastAPI, Pydantic, PyYAML, Uvicorn, pytest, httpx, soundfile, voxcpm, faster-whisper.

---

### Task 1: Project Tooling And Config Tests

**Files:**
- Create: `pyproject.toml`
- Create: `README.md`
- Create: `serverfactory/__init__.py`
- Create: `tests/test_config.py`
- Create: `serverfactory/config.py`

**Step 1: Write the failing test**

Test that default config points at the known WSL model paths, uses `127.0.0.1:8000`, and can be overridden from YAML.

**Step 2: Run test to verify it fails**

Run: `python -m pytest tests/test_config.py -v`

Expected: FAIL because `serverfactory.config` does not exist.

**Step 3: Write minimal implementation**

Add typed config models and `load_config(path: Path | None) -> Settings`.

**Step 4: Run test to verify it passes**

Run: `python -m pytest tests/test_config.py -v`

Expected: PASS.

**Step 5: Commit**

Run: `git add pyproject.toml README.md serverfactory tests && git commit -m "feat: add project config"`

### Task 2: Registry And Provider Contract

**Files:**
- Create: `tests/test_registry.py`
- Create: `serverfactory/providers/base.py`
- Create: `serverfactory/registry.py`

**Step 1: Write the failing test**

Test provider registration, metadata listing, modality filtering, and unknown-model errors.

**Step 2: Run test to verify it fails**

Run: `python -m pytest tests/test_registry.py -v`

Expected: FAIL because registry modules do not exist.

**Step 3: Write minimal implementation**

Add provider protocols, metadata dataclasses, registry lookup, and `UnknownModelError`.

**Step 4: Run test to verify it passes**

Run: `python -m pytest tests/test_registry.py -v`

Expected: PASS.

**Step 5: Commit**

Run: `git add serverfactory/providers/base.py serverfactory/registry.py tests/test_registry.py && git commit -m "feat: add provider registry"`

### Task 3: API App With Fake Providers

**Files:**
- Create: `tests/test_api.py`
- Create: `serverfactory/auth.py`
- Create: `serverfactory/api.py`

**Step 1: Write the failing test**

Test `/health`, `/v1/models`, `/v1/audio/speech`, `/v1/audio/transcriptions`, auth behavior, and unknown model handling using fake providers.

**Step 2: Run test to verify it fails**

Run: `python -m pytest tests/test_api.py -v`

Expected: FAIL because the API app does not exist.

**Step 3: Write minimal implementation**

Add `create_app(settings, registry)`, JSON request models, multipart upload handling, WAV response support, and structured error responses.

**Step 4: Run test to verify it passes**

Run: `python -m pytest tests/test_api.py -v`

Expected: PASS.

**Step 5: Commit**

Run: `git add serverfactory/auth.py serverfactory/api.py tests/test_api.py && git commit -m "feat: add audio api endpoints"`

### Task 4: Local Model Providers

**Files:**
- Create: `tests/test_local_providers.py`
- Create: `serverfactory/providers/voxcpm2.py`
- Create: `serverfactory/providers/faster_whisper.py`

**Step 1: Write the failing test**

Test lazy import behavior and that fake injected runtimes receive the expected parameters.

**Step 2: Run test to verify it fails**

Run: `python -m pytest tests/test_local_providers.py -v`

Expected: FAIL because provider modules do not exist.

**Step 3: Write minimal implementation**

Implement lazy-loaded VoxCPM2 speech synthesis and faster-whisper transcription providers with per-provider locks.

**Step 4: Run test to verify it passes**

Run: `python -m pytest tests/test_local_providers.py -v`

Expected: PASS.

**Step 5: Commit**

Run: `git add serverfactory/providers/voxcpm2.py serverfactory/providers/faster_whisper.py tests/test_local_providers.py && git commit -m "feat: add local audio providers"`

### Task 5: Server Entrypoint And Smoke Commands

**Files:**
- Create: `config.example.yaml`
- Create: `serverfactory/main.py`
- Update: `README.md`

**Step 1: Write the failing test**

Add a small test that `build_default_registry(settings)` registers the two default local model ids.

**Step 2: Run test to verify it fails**

Run: `python -m pytest tests/test_app_factory.py -v`

Expected: FAIL because app factory does not exist.

**Step 3: Write minimal implementation**

Add app factory, CLI env config support, and documented `uvicorn serverfactory.main:app` startup flow.

**Step 4: Run test to verify it passes**

Run: `python -m pytest tests/test_app_factory.py -v`

Expected: PASS.

**Step 5: Commit**

Run: `git add config.example.yaml serverfactory/main.py README.md tests/test_app_factory.py && git commit -m "feat: add server entrypoint"`

### Task 6: Verification

**Files:**
- No new files.

**Step 1: Run full unit test suite**

Run: `python -m pytest -v`

Expected: all tests pass.

**Step 2: Import the ASGI app**

Run: `python -c "from serverfactory.main import app; print(app.title)"`

Expected: prints `ServerFactory`.

**Step 3: Optional real-model smoke**

Run only when GPU memory and dependencies are available:

- Start: `uvicorn serverfactory.main:app --host 127.0.0.1 --port 8000`
- Health: `curl http://127.0.0.1:8000/health`
- Models: `curl http://127.0.0.1:8000/v1/models`

Do not run heavy TTS or ASR smoke tests unless the operator approves GPU use.
