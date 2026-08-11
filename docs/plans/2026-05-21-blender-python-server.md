# Blender Python Server Implementation Plan

> **Execution:** Implement in this session with TDD.

**Goal:** Add a generic `blender-python` model server that accepts uploaded Blender Python scripts and assets, runs them with Windows Blender, archives server-side run files under this project, and returns outputs as metadata plus optional base64.

**Architecture:** Add a subprocess-backed provider with per-run directories under `runs/blender/<run_id>/`. Add a multipart API endpoint that accepts `script`, optional `assets`, optional JSON `params`, `timeout`, and `return_files`. Add a standalone client that uploads files and writes returned base64 outputs locally.

**Tech Stack:** FastAPI multipart uploads, Python subprocess, Windows Blender executable called from WSL, pytest.

---

### Task 1: Tests

**Files:**
- Create: `tests/test_blender_python_provider.py`
- Create: `tests/test_blender_python_client.py`
- Modify: `tests/test_config.py`
- Modify: `tests/test_app_factory.py`
- Modify: `tests/test_api.py`

**Steps:**
1. Write failing tests for config defaults and registry registration.
2. Write failing provider tests for run directory creation, env/args passed to subprocess, output collection, and base64 return.
3. Write failing API test for multipart `/v1/blender/scripts`.
4. Write failing client test for multipart upload and output decoding.
5. Run the focused tests and verify they fail because implementation is missing.

### Task 2: Provider And API

**Files:**
- Modify: `serverfactory/config.py`
- Create: `serverfactory/providers/blender_python.py`
- Modify: `serverfactory/api.py`
- Modify: `serverfactory/main.py`

**Steps:**
1. Add `BlenderPythonConfig`.
2. Implement `BlenderPythonProvider.run_script`.
3. Add `/v1/blender/scripts`.
4. Register provider in the default registry.
5. Run focused tests and verify green.

### Task 3: Client And Docs

**Files:**
- Create: `clients/blender-python.py`
- Modify: `serverfactory/help.py`
- Modify: `README.md`
- Modify: `docs/downstream-api-usage.md`
- Modify: `config.example.yaml`

**Steps:**
1. Add standalone copyable client.
2. Add help payload entry and usage.
3. Document input/output contract and server-side output directory.
4. Run full tests.
5. Run a minimal local smoke with a fake runner or Blender health check when available.
