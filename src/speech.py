"""
speech.py — Tacura v3.0 Speech Recognition

Uses faster-whisper (offline, runs on Pi CPU).
VAD filter cuts transcription from ~30s to ~4s.
Two modes:
  listen_letter()    — expects a single A-Z letter
  listen_free_text() — expects any spoken phrase (for web search / transcribe)
"""

import re
import os
import logging
import numpy as np
import sounddevice as sd
from faster_whisper import WhisperModel

log = logging.getLogger("tacura.speech")

MODEL_PATH = os.path.join(os.path.dirname(__file__), "models", "faster-whisper-tiny")

PHONETIC = {
    "AY": "A", "BEE": "B", "SEE": "C", "CEE": "C", "DEE": "D",
    "EE":  "E", "EF":  "F", "GEE": "G", "AITCH": "H", "EYE": "I",
    "JAY": "J", "KAY": "K", "EL":  "L", "EM":  "M", "EN":  "N",
    "OH":  "O", "PEE": "P", "CUE": "Q", "QUE": "Q", "AR":  "R",
    "ESS": "S", "TEE": "T", "YOU": "U", "VEE": "V", "WYE": "Y",
    "ZEE": "Z", "ZED": "Z",
}


def _find_mic() -> int | None:
    devs = sd.query_devices()
    for i, d in enumerate(devs):
        if d["max_input_channels"] > 0:
            name = d["name"].lower()
            if any(x in name for x in ("usb", "webcam", "c270", "mic")):
                return i
    return sd.default.device[0] if sd.default.device else None


class TacuraEars:
    def __init__(self):
        log.info("Loading Whisper tiny model (first load ~10s)...")
        self.model = WhisperModel(
            MODEL_PATH,
            device="cpu",
            compute_type="int8",
            local_files_only=True,
            num_workers=1,
        )
        self.mic = _find_mic()
        if self.mic is not None:
            log.info(f"Mic: {sd.query_devices(self.mic)['name']}")
        else:
            log.warning("No mic device found")

    def _record(self, duration: float, fs: int = 16000) -> np.ndarray | None:
        try:
            rec = sd.rec(
                int(duration * fs),
                samplerate=fs,
                channels=1,
                dtype="float32",
                device=self.mic,
            )
            sd.wait()
            return rec.flatten()
        except Exception as e:
            log.error(f"Mic record error: {e}")
            return None

    def _transcribe_raw(self, audio: np.ndarray) -> str | None:
        rms = float(np.sqrt(np.mean(audio ** 2)))
        if rms < 0.004:
            log.debug("Clip too quiet")
            return None
        try:
            segs, _ = self.model.transcribe(
                audio,
                beam_size=1,
                language="en",
                vad_filter=True,
                vad_parameters={"min_silence_duration_ms": 300, "speech_pad_ms": 80},
                no_speech_threshold=0.6,
                condition_on_previous_text=False,
            )
            raw = "".join(s.text for s in segs).strip().upper()
            log.info(f"[STT raw] '{raw}'")
            return raw or None
        except Exception as e:
            log.error(f"Whisper error: {e}")
            return None

    def listen_letter(self, duration: float = 2.5) -> str | None:
        """Record and return a single letter A-Z, or None."""
        audio = self._record(duration)
        if audio is None:
            return None
        raw = self._transcribe_raw(audio)
        if not raw:
            return None
        return _extract_letter(raw)

    def listen_free_text(self, duration: float = 4.0) -> str | None:
        """Record and return the full transcribed phrase."""
        audio = self._record(duration)
        if audio is None:
            return None
        raw = self._transcribe_raw(audio)
        if not raw:
            return None
        # Clean up Whisper artefacts
        text = raw.strip().strip(".,!?").strip()
        return text if text else None


def _extract_letter(text: str) -> str | None:
    text = re.sub(r"[^A-Z\s]", "", text.upper()).strip()
    words = text.split()
    for w in words:
        if w in PHONETIC:
            return PHONETIC[w]
    for w in words:
        if len(w) == 1 and w.isalpha():
            return w
    for ch in text:
        if ch.isalpha():
            return ch
    return None


if __name__ == "__main__":
    ears = TacuraEars()
    while True:
        input("\nEnter to record letter...")
        r = ears.listen_letter()
        print(f"Letter: {r}")
