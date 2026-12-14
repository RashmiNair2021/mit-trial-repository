"""Voice input: record from the microphone and transcribe speech in any language.

Speech recognition runs locally with faster-whisper (OpenAI Whisper models,
99 languages). With translate=True, Whisper translates the speech straight
into English, so the rest of the pipeline only has to understand English.
The model is downloaded once, on first use, and then works offline.
"""
from __future__ import annotations

import logging
import threading
from dataclasses import dataclass
from pathlib import Path

log = logging.getLogger(__name__)

SAMPLE_RATE = 16_000  # Whisper expects 16 kHz mono


@dataclass
class Transcript:
    language: str
    language_probability: float
    original: str  # in the spoken language ("" if not requested)
    english: str


def record(max_seconds: float = 30.0):
    """Record from the default microphone until Enter is pressed (or max_seconds).

    Returns a float32 numpy array at 16 kHz.
    """
    try:
        import numpy as np
        import sounddevice as sd
    except ImportError as e:  # pragma: no cover - depends on the machine
        raise SystemExit("Microphone input needs: pip install sounddevice numpy") from e

    chunks: list = []
    stop = threading.Event()

    def callback(indata, frames, time_info, status):  # pragma: no cover - audio thread
        if status:
            log.debug("audio status: %s", status)
        chunks.append(indata.copy())

    print(f"🎤  Recording... speak now. Press Enter to stop (max {max_seconds:.0f}s).")
    with sd.InputStream(samplerate=SAMPLE_RATE, channels=1, dtype="float32", callback=callback):
        t = threading.Thread(target=lambda: (input(), stop.set()), daemon=True)
        t.start()
        stop.wait(timeout=max_seconds)
    print("⏹  Recording stopped.")
    if not chunks:
        raise SystemExit("No audio was captured. Check your microphone permissions.")
    return np.concatenate(chunks, axis=0).flatten()


def save_wav(audio, path: Path) -> None:
    """Keep a copy of the recording (16-bit PCM WAV) for your records."""
    import wave

    import numpy as np

    pcm = (np.clip(audio, -1, 1) * 32767).astype("<i2")
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SAMPLE_RATE)
        w.writeframes(pcm.tobytes())


_MODELS: dict = {}


def _model(size: str, device: str, compute_type: str):
    try:
        from faster_whisper import WhisperModel
    except ImportError as e:  # pragma: no cover
        raise SystemExit("Speech recognition needs: pip install faster-whisper") from e
    key = (size, device, compute_type)
    if key not in _MODELS:
        log.info("loading Whisper model '%s' (first run downloads it)", size)
        _MODELS[key] = WhisperModel(size, device=device, compute_type=compute_type)
    return _MODELS[key]


def transcribe(audio, model_size: str = "small", language: str | None = None, keep_original: bool = True,
               device: str = "auto", compute_type: str = "int8") -> Transcript:
    """Transcribe a numpy array or an audio file path (wav, mp3, m4a, ...).

    language: ISO code such as "hi", "mr", "ta", "es"; None lets Whisper detect it.
    Decoding uses temperature 0 (greedy), so the same audio gives the same text.
    """
    if isinstance(audio, (str, Path)):
        audio = str(audio)
    model = _model(model_size, device, compute_type)
    opts = dict(language=language, beam_size=5, temperature=0.0, vad_filter=True)

    segs, info = model.transcribe(audio, task="translate", **opts)
    english = " ".join(s.text.strip() for s in segs).strip()

    original = ""
    if keep_original:
        if info.language == "en":
            original = english
        else:
            segs, _ = model.transcribe(audio, task="transcribe", **{**opts, "language": info.language})
            original = " ".join(s.text.strip() for s in segs).strip()

    return Transcript(info.language, float(info.language_probability), original, english)
