# IndexTTS2 Single Speech Implementation Plan

> **Execution:** REQUIRED SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Add a single-utterance IndexTTS2 model provider and one copyable downstream client at `clients/indextts2.py`.

**Architecture:** Reuse the existing `/v1/audio/speech` endpoint and provider registry. Add an `IndexTTS2Provider` that defaults to an isolated `conda run -n indextts` runner, runs `tts.infer(...)` into a temporary WAV file, and returns the bytes through the existing response path.

**Tech Stack:** Python 3.12, FastAPI, pytest, stdlib urllib client, IndexTTS2 vendor runtime.

---

### Task 1: Config

**Files:**
- Modify: `serverfactory/config.py`
- Modify: `config.example.yaml`
- Test: `tests/test_config.py`

**Step 1: Write the failing test**

Add assertions that default config includes `models.indextts2` with path `/mnt/d/Novel2Anime/models/TTS/IndexTTS-2`, vendor root `/home/lby/GitHub/NovelToAnime/server/tts/index_tts/vendor/index_tts`, `use_cuda_kernel=False`, `emo_alpha=0.55`, and `max_text_tokens_per_segment=120`.

**Step 2: Run test to verify it fails**

Run: `python -m pytest tests/test_config.py -v`

Expected: FAIL because `indextts2` config does not exist.

**Step 3: Write minimal implementation**

Add `IndexTTS2Config`, wire it into `ModelsConfig`, and support YAML overrides.

**Step 4: Run test to verify it passes**

Run: `python -m pytest tests/test_config.py -v`

Expected: PASS.

**Step 5: Commit**

Run: `git add serverfactory/config.py config.example.yaml tests/test_config.py && git commit -m "feat: add indextts2 config"`

### Task 2: Provider

**Files:**
- Create: `serverfactory/providers/indextts2.py`
- Test: `tests/test_indextts2_provider.py`

**Step 1: Write the failing test**

Test that the provider lazy-loads once, forwards `prompt_wav`, text, output path, `emo_vector`, `emo_alpha`, `use_emo_text`, `emo_text`, and `max_text_tokens_per_segment` to the fake runtime, then returns `audio/wav` bytes.

**Step 2: Run test to verify it fails**

Run: `python -m pytest tests/test_indextts2_provider.py -v`

Expected: FAIL because `IndexTTS2Provider` does not exist.

**Step 3: Write minimal implementation**

Implement provider with temp WAV output, per-provider lock, metadata, health checks, an isolated subprocess runner for the default runtime, and an injected in-process path for unit tests.

**Step 4: Run test to verify it passes**

Run: `python -m pytest tests/test_indextts2_provider.py -v`

Expected: PASS.

**Step 5: Commit**

Run: `git add serverfactory/providers/indextts2.py tests/test_indextts2_provider.py && git commit -m "feat: add indextts2 provider"`

### Task 2.5: Runtime Isolation

**Files:**
- Modify: `serverfactory/config.py`
- Modify: `serverfactory/providers/indextts2.py`
- Create: `serverfactory/providers/indextts2_runner.py`
- Modify: `tests/test_config.py`
- Modify: `tests/test_indextts2_provider.py`

**Reason:** The main ServerFactory environment uses a `transformers` version that cannot import the IndexTTS2 vendor runtime. The existing `indextts` conda environment can import it successfully.

**Expected:** Default `indextts2.runtime` is `subprocess`; provider executes `conda run -n indextts python -m serverfactory.providers.indextts2_runner`.

### Task 3: API Wiring

**Files:**
- Modify: `serverfactory/main.py`
- Modify: `tests/test_app_factory.py`
- Modify: `tests/test_api.py`

**Step 1: Write the failing test**

Assert `build_default_registry(Settings())` lists `indextts2`. Add endpoint coverage using a fake TTS provider that requires `prompt_wav`.

**Step 2: Run test to verify it fails**

Run: `python -m pytest tests/test_app_factory.py tests/test_api.py -v`

Expected: FAIL because registry does not include IndexTTS2 and request schema does not forward IndexTTS2 fields.

**Step 3: Write minimal implementation**

Register `IndexTTS2Provider` and extend `SpeechRequest` with IndexTTS2-specific optional fields.

**Step 4: Run test to verify it passes**

Run: `python -m pytest tests/test_app_factory.py tests/test_api.py -v`

Expected: PASS.

**Step 5: Commit**

Run: `git add serverfactory/main.py serverfactory/api.py tests/test_app_factory.py tests/test_api.py && git commit -m "feat: wire indextts2 speech api"`

### Task 4: Downstream Client

**Files:**
- Create: `clients/indextts2.py`
- Test: `tests/test_indextts2_client.py`
- Modify: `README.md`
- Modify: `docs/downstream-api-usage.md`

**Step 1: Write the failing test**

Test that `clients/indextts2.py` sends JSON to `/v1/audio/speech`, includes `Authorization: Bearer serverfactory-token`, uses model `indextts2`, includes `prompt_wav`, writes returned WAV bytes, and supports CLI argument parsing.

**Step 2: Run test to verify it fails**

Run: `python -m pytest tests/test_indextts2_client.py -v`

Expected: FAIL because client file does not exist.

**Step 3: Write minimal implementation**

Add standalone stdlib urllib client with `generate(...)` and CLI args.

**Step 4: Run test to verify it passes**

Run: `python -m pytest tests/test_indextts2_client.py -v`

Expected: PASS.

**Step 5: Commit**

Run: `git add clients/indextts2.py tests/test_indextts2_client.py README.md docs/downstream-api-usage.md && git commit -m "feat: add indextts2 downstream client"`

### Task 5: Verification

**Files:**
- No new files.

**Step 1: Run full unit suite**

Run: `python -m pytest -v`

Expected: all tests pass.

**Step 2: Check client help**

Run: `python clients/indextts2.py --help`

Expected: CLI help prints text, prompt-wav, output, base-url, token, and emotion options.

**Step 3: Optional real-model smoke**

Run only if a known prompt WAV path is available and GPU memory is acceptable:

```bash
python clients/indextts2.py \
  --base-url http://127.0.0.1:8000 \
  --text '到！这是 IndexTTS2 单句合成测试。' \
  --prompt-wav /path/to/reference.wav \
  --output /tmp/indextts2.wav
```
