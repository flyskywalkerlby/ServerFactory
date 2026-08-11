from __future__ import annotations

import json
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any


def main(argv: Sequence[str] | None = None) -> int:
    del argv
    payload = json.loads(sys.stdin.read())
    _ensure_vendor_path(str(payload["vendor_root"]))

    from indextts.infer_v2 import IndexTTS2

    output_path = Path(str(payload["output_path"]))
    output_path.parent.mkdir(parents=True, exist_ok=True)

    tts = IndexTTS2(
        cfg_path=str(payload["config_path"]),
        model_dir=str(payload["model_dir"]),
        use_fp16=bool(payload["use_fp16"]),
        device=str(payload["device"]),
        use_cuda_kernel=bool(payload["use_cuda_kernel"]),
    )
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
    tts.infer(**kwargs)
    return 0


def _ensure_vendor_path(vendor_root: str) -> None:
    if vendor_root not in sys.path:
        sys.path.insert(0, vendor_root)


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
