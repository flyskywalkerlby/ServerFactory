from __future__ import annotations

import contextlib
import json
import sys
import traceback
from pathlib import Path
from typing import Any, TextIO


def main() -> int:
    protocol_out = sys.stdout
    # Keep stdout as a strict JSON-lines protocol channel. IndexTTS2 and its
    # dependencies can print during import or inference, so redirect normal
    # stdout to stderr before loading vendor code.
    sys.stdout = sys.stderr

    init = _read_message()
    if init.get("type") != "init":
        _send(protocol_out, {"type": "ready", "ok": False, "error": "expected init message"})
        return 2
    try:
        payload = _mapping(init.get("payload"))
        _ensure_vendor_path(str(payload["vendor_root"]))

        from indextts.infer_v2 import IndexTTS2

        model = IndexTTS2(
            cfg_path=str(payload["config_path"]),
            model_dir=str(payload["model_dir"]),
            use_fp16=bool(payload["use_fp16"]),
            device=str(payload["device"]),
            use_cuda_kernel=bool(payload["use_cuda_kernel"]),
        )
    except Exception as exc:
        traceback.print_exc(file=sys.stderr)
        _send(protocol_out, {"type": "ready", "ok": False, "error": str(exc)})
        return 1

    _send(protocol_out, {"type": "ready", "ok": True})
    for raw in sys.stdin:
        if not raw.strip():
            continue
        try:
            message = json.loads(raw)
        except json.JSONDecodeError as exc:
            _send(protocol_out, {"type": "error", "ok": False, "error": str(exc)})
            continue
        if not isinstance(message, dict):
            _send(protocol_out, {"type": "error", "ok": False, "error": "message must be object"})
            continue
        if message.get("type") == "shutdown":
            _send(protocol_out, {"type": "shutdown", "ok": True})
            return 0
        if message.get("type") != "infer":
            _send(protocol_out, {"type": "error", "ok": False, "error": "unknown message type"})
            continue
        request_id = str(message.get("id") or "")
        try:
            _infer(model, _mapping(message.get("payload")))
        except Exception as exc:
            traceback.print_exc(file=sys.stderr)
            _send(protocol_out, {"type": "result", "id": request_id, "ok": False, "error": str(exc)})
            continue
        _send(protocol_out, {"type": "result", "id": request_id, "ok": True})
    return 0


def _infer(model: Any, payload: dict[str, Any]) -> None:
    output_path = Path(str(payload["output_path"]))
    output_path.parent.mkdir(parents=True, exist_ok=True)
    kwargs = {
        "spk_audio_prompt": str(payload["prompt_wav"]),
        "text": str(payload["text"]),
        "output_path": str(output_path),
        "emo_audio_prompt": _optional_str(payload.get("emo_audio_prompt")),
        "emo_vector": _optional_list(payload.get("emo_vector")),
        "emo_alpha": float(payload["emo_alpha"]),
        "use_emo_text": bool(payload["use_emo_text"]),
        "emo_text": _optional_str(payload.get("emo_text")),
        "use_random": bool(payload.get("use_random", False)),
        "interval_silence": int(payload.get("interval_silence", 200)),
        "verbose": False,
        "max_text_tokens_per_segment": int(payload["max_text_tokens_per_segment"]),
    }
    generation_kwargs = payload.get("generation_kwargs")
    if isinstance(generation_kwargs, dict):
        kwargs.update(generation_kwargs)
    with contextlib.redirect_stdout(sys.stderr):
        model.infer(**kwargs)


def _read_message() -> dict[str, Any]:
    raw = sys.stdin.readline()
    if not raw:
        return {}
    data = json.loads(raw)
    if not isinstance(data, dict):
        return {}
    return data


def _send(stream: TextIO, payload: dict[str, object]) -> None:
    stream.write(json.dumps(payload, ensure_ascii=False) + "\n")
    stream.flush()


def _ensure_vendor_path(vendor_root: str) -> None:
    if vendor_root not in sys.path:
        sys.path.insert(0, vendor_root)


def _mapping(value: Any) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise TypeError("payload must be a JSON object")
    return value


def _optional_list(value: Any) -> list[float] | None:
    if value is None:
        return None
    return [float(item) for item in value]


def _optional_str(value: Any) -> str | None:
    if value is None:
        return None
    return str(value)


if __name__ == "__main__":
    raise SystemExit(main())
