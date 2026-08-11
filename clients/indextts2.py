from __future__ import annotations

import argparse
import json
import mimetypes
import uuid
from collections.abc import Sequence
from pathlib import Path
from typing import Any, Callable
from urllib.error import HTTPError
from urllib.request import Request, urlopen


"""
IndexTTS2 client for ServerFactory.

Copy this single file to a downstream project and call it directly:

    python indextts2.py --text "到！这是语音合成测试。" --prompt-audio ref.wav --output out.wav --base-url http://127.0.0.1:8866

Or call generate(...) from code if you load/rename this file as a normal Python module.
"""


BASE_URL = "http://127.0.0.1:8866"
TOKEN = "serverfactory-token"
MODEL = "indextts2"


class IndexTTS2ClientError(RuntimeError):
    pass


def generate(
    text: str,
    prompt_or_output_path: str | Path | None,
    output_path: str | Path | None = None,
    *,
    base_url: str = BASE_URL,
    token: str = TOKEN,
    prompt_audio: str | Path | None = None,
    prompt_wav: str | None = None,
    emo_audio: str | Path | None = None,
    emo_audio_prompt: str | None = None,
    emotion: str | None = None,
    emo_vector: list[float] | None = None,
    emo_alpha: float | None = None,
    delivery: str | None = None,
    intensity: str | None = None,
    use_emo_text: bool = False,
    emo_text: str | None = None,
    use_random: bool | None = None,
    interval_silence: int | None = None,
    max_text_tokens_per_segment: int | None = None,
    do_sample: bool | None = None,
    top_p: float | None = None,
    top_k: int | None = None,
    temperature: float | None = None,
    length_penalty: float | None = None,
    num_beams: int | None = None,
    repetition_penalty: float | None = None,
    max_mel_tokens: int | None = None,
    timeout: float = 300.0,
    opener: Callable[[Request, float], Any] | None = None,
) -> Path:
    if output_path is None:
        output_path = prompt_or_output_path
    else:
        if prompt_wav is None and prompt_or_output_path is not None:
            prompt_wav = str(prompt_or_output_path)
    if output_path is None:
        raise IndexTTS2ClientError("output_path is required.")

    speaker_sources = [prompt_audio is not None, bool(prompt_wav)]
    if sum(1 for item in speaker_sources if item) != 1:
        raise IndexTTS2ClientError("Use exactly one speaker prompt source: prompt_audio or prompt_wav.")
    if emo_audio is not None and emo_audio_prompt:
        raise IndexTTS2ClientError("Use either emo_audio or emo_audio_prompt, not both.")

    payload: dict[str, Any] = {
        "model": MODEL,
        "input": text,
        "response_format": "wav",
    }
    if prompt_wav:
        payload["prompt_wav"] = prompt_wav
    if emo_audio_prompt:
        payload["emo_audio_prompt"] = emo_audio_prompt
    if emotion is not None:
        payload["emotion"] = emotion
    if emo_vector is not None:
        payload["emo_vector"] = emo_vector
    if emo_alpha is not None:
        payload["emo_alpha"] = emo_alpha
    if delivery is not None:
        payload["delivery"] = delivery
    if intensity is not None:
        payload["intensity"] = intensity
    if use_emo_text:
        payload["use_emo_text"] = True
    if emo_text is not None:
        payload["emo_text"] = emo_text
    if use_random is not None:
        payload["use_random"] = use_random
    if interval_silence is not None:
        payload["interval_silence"] = interval_silence
    if max_text_tokens_per_segment is not None:
        payload["max_text_tokens_per_segment"] = max_text_tokens_per_segment
    for key, value in {
        "do_sample": do_sample,
        "top_p": top_p,
        "top_k": top_k,
        "temperature": temperature,
        "length_penalty": length_penalty,
        "num_beams": num_beams,
        "repetition_penalty": repetition_penalty,
        "max_mel_tokens": max_mel_tokens,
    }.items():
        if value is not None:
            payload[key] = value

    if prompt_audio is not None or emo_audio is not None:
        fields = {key: _form_value(value) for key, value in payload.items()}
        if emo_vector is not None:
            fields["emo_vector"] = ",".join(str(item) for item in emo_vector)
        files: list[tuple[str, Path]] = []
        if prompt_audio is not None:
            files.append(("prompt_audio", Path(prompt_audio)))
        if emo_audio is not None:
            files.append(("emo_audio", Path(emo_audio)))
        body, content_type = _multipart_body(fields, files)
        request = Request(
            f"{base_url.rstrip('/')}/v1/audio/speech/indextts2",
            data=body,
            headers={
                "Authorization": f"Bearer {token}",
                "Content-Type": content_type,
            },
            method="POST",
        )
    else:
        request = Request(
            f"{base_url.rstrip('/')}/v1/audio/speech",
            data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/json",
            },
            method="POST",
        )

    try:
        with (opener or _default_open)(request, timeout) as response:
            audio = response.read()
    except HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise IndexTTS2ClientError(f"HTTP {exc.code}: {detail}") from exc

    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(audio)
    return path


def _default_open(request: Request, timeout: float) -> Any:
    return urlopen(request, timeout=timeout)


def _multipart_body(fields: dict[str, str], files: list[tuple[str, Path]]) -> tuple[bytes, str]:
    boundary = f"serverfactory-{uuid.uuid4().hex}"
    lines: list[bytes] = []
    for name, value in fields.items():
        lines.extend(
            [
                f"--{boundary}".encode("utf-8"),
                f'Content-Disposition: form-data; name="{name}"'.encode("utf-8"),
                b"",
                value.encode("utf-8"),
            ]
        )
    for field_name, path in files:
        content_type = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
        lines.extend(
            [
                f"--{boundary}".encode("utf-8"),
                (
                    f'Content-Disposition: form-data; name="{field_name}"; '
                    f'filename="{path.name}"'
                ).encode("utf-8"),
                f"Content-Type: {content_type}".encode("utf-8"),
                b"",
                path.read_bytes(),
            ]
        )
    lines.extend([f"--{boundary}--".encode("utf-8"), b""])
    return b"\r\n".join(lines), f"multipart/form-data; boundary={boundary}"


def _form_value(value: object) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, list):
        return ",".join(str(item) for item in value)
    return str(value)


def parse_emo_vector(value: str | None) -> list[float] | None:
    if value is None or value.strip() == "":
        return None
    try:
        vector = [float(item.strip()) for item in value.split(",")]
    except ValueError as exc:
        raise argparse.ArgumentTypeError("emo-vector must be comma-separated numbers") from exc
    if len(vector) != 8:
        raise argparse.ArgumentTypeError("emo-vector must contain exactly 8 numbers")
    return vector


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Generate WAV audio with ServerFactory IndexTTS2.")
    parser.add_argument("--text", required=True, help="Text to synthesize.")
    prompt_group = parser.add_mutually_exclusive_group(required=True)
    prompt_group.add_argument("--prompt-audio", type=Path, help="Reference speaker audio file to upload.")
    prompt_group.add_argument("--prompt-wav", help="Reference speaker WAV path on the server.")
    emo_audio_group = parser.add_mutually_exclusive_group()
    emo_audio_group.add_argument("--emo-audio", type=Path, help="Optional emotion reference audio file to upload.")
    emo_audio_group.add_argument("--emo-audio-prompt", help="Optional emotion reference WAV path on the server.")
    parser.add_argument("--output", required=True, type=Path, help="Output WAV path.")
    parser.add_argument("--base-url", default=BASE_URL, help="ServerFactory base URL.")
    parser.add_argument("--token", default=TOKEN, help="Bearer token.")
    parser.add_argument(
        "--emotion",
        choices=["happy", "angry", "sad", "fear", "disgust", "melancholy", "surprise", "calm"],
        default=None,
        help="Optional built-in emotion preset.",
    )
    parser.add_argument(
        "--emo-vector",
        type=parse_emo_vector,
        default=None,
        help="Optional 8-number emotion vector, comma-separated. Example: 0,0,0,0,0,0,0,0.9",
    )
    parser.add_argument("--emo-alpha", type=float, default=None, help="Optional emotion blend strength.")
    parser.add_argument(
        "--delivery",
        choices=["normal", "whisper", "shout", "scream", "trembling", "crying", "urgent", "exhausted"],
        default=None,
        help="Optional delivery style; requires --emotion.",
    )
    parser.add_argument(
        "--intensity",
        choices=["low", "medium", "high"],
        default=None,
        help="Optional emotion intensity; requires --emotion.",
    )
    parser.add_argument("--use-emo-text", action="store_true", help="Use emotion text control.")
    parser.add_argument("--emo-text", default=None, help="Optional emotion text prompt.")
    parser.add_argument("--use-random", action="store_true", help="Enable IndexTTS2 random emotion sampling.")
    parser.add_argument("--interval-silence", type=int, default=None, help="Silence between text segments in ms.")
    parser.add_argument(
        "--max-text-tokens-per-segment",
        type=int,
        default=None,
        help="Optional max text tokens per synthesis segment.",
    )
    parser.add_argument("--do-sample", action="store_true", default=None, help="Set generation do_sample=true.")
    parser.add_argument("--top-p", type=float, default=None, help="Optional generation top_p.")
    parser.add_argument("--top-k", type=int, default=None, help="Optional generation top_k.")
    parser.add_argument("--temperature", type=float, default=None, help="Optional generation temperature.")
    parser.add_argument("--length-penalty", type=float, default=None, help="Optional generation length penalty.")
    parser.add_argument("--num-beams", type=int, default=None, help="Optional generation beam count.")
    parser.add_argument("--repetition-penalty", type=float, default=None, help="Optional repetition penalty.")
    parser.add_argument("--max-mel-tokens", type=int, default=None, help="Optional max mel tokens.")
    parser.add_argument("--timeout", type=float, default=300.0, help="Request timeout in seconds.")
    args = parser.parse_args(argv)

    path = generate(
        args.text,
        args.output,
        base_url=args.base_url,
        token=args.token,
        prompt_audio=args.prompt_audio,
        prompt_wav=args.prompt_wav,
        emo_audio=args.emo_audio,
        emo_audio_prompt=args.emo_audio_prompt,
        emotion=args.emotion,
        emo_vector=args.emo_vector,
        emo_alpha=args.emo_alpha,
        delivery=args.delivery,
        intensity=args.intensity,
        use_emo_text=args.use_emo_text,
        emo_text=args.emo_text,
        use_random=args.use_random if args.use_random else None,
        interval_silence=args.interval_silence,
        max_text_tokens_per_segment=args.max_text_tokens_per_segment,
        do_sample=args.do_sample,
        top_p=args.top_p,
        top_k=args.top_k,
        temperature=args.temperature,
        length_penalty=args.length_penalty,
        num_beams=args.num_beams,
        repetition_penalty=args.repetition_penalty,
        max_mel_tokens=args.max_mel_tokens,
        timeout=args.timeout,
    )
    print(f"wrote {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
