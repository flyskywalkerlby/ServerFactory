# IndexTTS2 Single Speech API Design

Date: 2026-05-11

## Goal

Add IndexTTS2 as another local TTS model in ServerFactory. The first IndexTTS2 release supports single-utterance synthesis only: downstream sends text plus a speaker prompt WAV and receives a WAV response.

## Model

- Model id: `indextts2`
- Model directory: `/mnt/d/Novel2Anime/models/TTS/IndexTTS-2`
- Vendor root: `/home/lby/GitHub/NovelToAnime/server/tts/index_tts/vendor/index_tts`
- Default runtime: subprocess through conda env `indextts`
- Runtime class: `indextts.infer_v2.IndexTTS2`
- Reference call:

```python
tts = IndexTTS2(
    cfg_path="/mnt/d/Novel2Anime/models/TTS/IndexTTS-2/config.yaml",
    model_dir="/mnt/d/Novel2Anime/models/TTS/IndexTTS-2",
    use_cuda_kernel=False,
)
tts.infer(
    spk_audio_prompt="prompt.wav",
    text="text",
    output_path="out.wav",
    emo_vector=[0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.9],
    emo_alpha=0.55,
    use_emo_text=False,
    emo_text=None,
    verbose=False,
    max_text_tokens_per_segment=120,
)
```

## API Shape

Reuse the existing OpenAI-style speech endpoint:

```text
POST /v1/audio/speech
Content-Type: application/json
Authorization: Bearer serverfactory-token
```

Request body:

```json
{
  "model": "indextts2",
  "input": "要合成的文本",
  "prompt_wav": "/path/to/reference.wav",
  "emo_vector": [0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.9],
  "emo_alpha": 0.55,
  "use_emo_text": false,
  "emo_text": null,
  "max_text_tokens_per_segment": 120
}
```

Response:

```text
200 OK
Content-Type: audio/wav
```

The response body is WAV bytes.

## Provider Design

Add `IndexTTS2Provider` under `serverfactory/providers/indextts2.py`.

Provider behavior:

- Runs IndexTTS2 in the existing `indextts` conda environment by default.
- Sends a JSON payload to a small Python runner module and reads the generated temporary WAV.
- Keeps an optional `in_process` runtime path for tests or future environments where dependency versions match.
- Uses a per-provider lock, matching existing local TTS providers.
- Writes model output to a temporary WAV file, reads bytes, and deletes the temporary file.
- Returns `audio/wav`.

The provider should accept dependency injection in tests:

- fake model object
- fake model loader

This keeps unit tests independent of GPU, conda environment, and IndexTTS2 dependencies.

## Config

Extend `config.example.yaml` and `serverfactory.config` with:

```yaml
indextts2:
  path: /mnt/d/Novel2Anime/models/TTS/IndexTTS-2
  vendor_root: /home/lby/GitHub/NovelToAnime/server/tts/index_tts/vendor/index_tts
  device: cuda:0
  use_fp16: false
  use_cuda_kernel: false
  runtime: subprocess
  conda_env: indextts
  conda_executable: conda
  runner_timeout_seconds: 900
  emo_alpha: 0.55
  max_text_tokens_per_segment: 120
```

## Client

Add one model-specific downstream client:

```text
clients/indextts2.py
```

It must be standalone and directly copyable. It should expose CLI usage:

```bash
python indextts2.py \
  --base-url http://127.0.0.1:8000 \
  --text '要合成的文本' \
  --prompt-wav /path/to/reference.wav \
  --output out.wav
```

Defaults:

- token: `serverfactory-token`
- model: `indextts2`

## Non-Goals

- No batch manifest API in this release.
- No character/style profile resolution in this release.
- No NovelToAnime Step4 pipeline integration in this release.
- No server-side prompt library in this release.

## Later Extensions

- `indextts2-batch` API/client for segment manifests.
- Server-managed prompt wav registry.
- Character/style profile support.
- Emotion presets that map user-friendly names to vectors.
