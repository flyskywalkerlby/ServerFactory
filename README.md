# ServerFactory

ServerFactory is a local model API gateway. The first target is audio:

- VoxCPM2 TTS from `/mnt/d/Models/TTS/VoxCPM2`
- faster-whisper large-v3 ASR from `/mnt/d/Models/ASR/faster-whisper-large-v3`

The service is designed to run locally by default and can be exposed to other machines through SSH tunneling or by binding to a LAN interface with bearer-token auth enabled.

## Development

```bash
python -m pip install -e ".[dev]"
python -m pytest -v
```

## Run

Default local-only binding:

```bash
uvicorn serverfactory.main:app --host 127.0.0.1 --port 8000
```

Custom config:

```bash
SERVERFACTORY_CONFIG=config.example.yaml python -m serverfactory.main
```

Token auth uses the built-in default token `serverfactory-token`:

```bash
uvicorn serverfactory.main:app --host 127.0.0.1 --port 8000
curl -H 'Authorization: Bearer serverfactory-token' http://127.0.0.1:8000/v1/models
```

Copyable downstream client: [clients/python/serverfactory_client.py](clients/python/serverfactory_client.py)

SSH tunnel from another machine:

```bash
ssh -L 8000:127.0.0.1:8000 user@server
curl http://127.0.0.1:8000/health
```

LAN binding should set `host: 0.0.0.0` and a non-empty `api_token` in config.

## API

下游调用方使用说明见：[docs/downstream-api-usage.md](docs/downstream-api-usage.md)。

List models:

```bash
curl -H 'Authorization: Bearer serverfactory-token' http://127.0.0.1:8000/v1/models
```

TTS:

```bash
curl -X POST http://127.0.0.1:8000/v1/audio/speech \
  -H 'Authorization: Bearer serverfactory-token' \
  -H 'Content-Type: application/json' \
  -d '{"model":"voxcpm2-tts","input":"到！这是 ServerFactory 的语音合成测试。"}' \
  --output tts.wav
```

ASR:

```bash
curl -X POST http://127.0.0.1:8000/v1/audio/transcriptions \
  -H 'Authorization: Bearer serverfactory-token' \
  -F model=faster-whisper-large-v3 \
  -F language=zh \
  -F file=@sample.wav
```
