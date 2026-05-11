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
