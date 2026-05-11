# Local Audio API Gateway Design

Date: 2026-05-11

## Goal

Build ServerFactory as a local model API gateway. The first release exposes two local audio models as HTTP APIs:

- TTS: VoxCPM2 at `/mnt/d/Models/TTS/VoxCPM2`
- ASR: faster-whisper large-v3 at `/mnt/d/Models/ASR/faster-whisper-large-v3`

The service must be useful from the host machine and from other machines through SSH tunneling or explicit LAN binding.

## Recommendation

Use a lightweight FastAPI service with a provider registry. Keep the public API close to OpenAI audio endpoints where that shape fits:

- `GET /health`
- `GET /v1/models`
- `POST /v1/audio/speech`
- `POST /v1/audio/transcriptions`

This keeps the first version small while leaving room for later providers such as vLLM/OpenAI-compatible Qwen3.5, IndexTTS, ComfyUI, closed-source APIs, and other local services.

## Architecture

ServerFactory has three layers:

1. HTTP layer: FastAPI request parsing, file upload handling, response formatting, and bearer-token auth.
2. Service layer: model registry, input validation, job-level locking, and provider selection.
3. Provider layer: thin adapters around each model runtime.

The provider contract should be small:

- metadata: id, modality, backend, default parameters, load state
- health check
- lazy load
- inference method

Models should load lazily on first request by default. A later config flag can preload selected models during startup.

## Data Flow

TTS request:

1. Client posts JSON to `/v1/audio/speech`.
2. API validates `model`, `input`, and optional generation parameters.
3. Registry resolves the TTS provider.
4. Provider loads VoxCPM2 if needed, runs `generate`, writes WAV bytes in memory, and returns `audio/wav`.

ASR request:

1. Client posts multipart form data to `/v1/audio/transcriptions`.
2. API stores the uploaded audio in a temporary file.
3. Registry resolves the ASR provider.
4. Provider loads faster-whisper if needed, transcribes the file, and returns JSON with text, language, duration, and segments.
5. Temporary files are deleted after the request.

## Configuration

Use YAML for operator-facing config:

- bind host and port
- optional API token
- model paths
- device settings
- compute types
- lazy-load or preload behavior

Defaults should target the known WSL paths:

- `/mnt/d/Models/TTS/VoxCPM2`
- `/mnt/d/Models/ASR/faster-whisper-large-v3`

## Concurrency

Use a per-provider lock for the first release. This avoids GPU memory pressure and unsafe concurrent calls while keeping behavior predictable. Later releases can add provider-specific queues, batching, or separate worker processes.

## Error Handling

Return structured JSON errors:

- 400 for invalid request parameters
- 401 for missing or wrong bearer token when auth is enabled
- 404 for unknown model id
- 503 for unavailable model files or failed model load
- 500 for unexpected inference errors

Provider load errors should include the model id and sanitized exception message.

## Testing

Use TDD around code that does not require loading the real models:

- config defaults and environment override behavior
- registry lookup and model metadata
- auth dependency behavior
- response formatting for mocked TTS and ASR providers
- endpoint validation with fake providers

Real model smoke tests should be optional because they require GPU, local model files, and heavy dependencies.

## Non-Goals For First Release

- No Kubernetes, Triton, KServe, or Ray Serve.
- No distributed queue.
- No automatic model download.
- No web UI.
- No closed-source provider integration yet.

## Later Extensions

- vLLM/OpenAI-compatible Qwen3.5 provider
- IndexTTS provider
- ComfyUI workflow provider
- OpenAI-compatible chat/completions forwarding
- provider-level queueing and batching
- usage logging and request ids
- model preload control and unload endpoints
