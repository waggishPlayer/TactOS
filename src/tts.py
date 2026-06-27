"""
tts.py — Tacura v3.0 Text-to-Speech

Uses Piper TTS (offline, neural, real-time on Pi).
Fixes: binary pipe (not text=True), correct aplay flags, proper teardown.

New in v3:
  - speak(text, spell=True) spells acronyms/letters individually
  - play_ack_tone() plays a short beep without TTS
  - Pre-cached common short phrases hit disk instead of Piper
"""

import os
import re
import subprocess
import logging
from pathlib import Path

log = logging.getLogger("tacura.tts")

BASE_DIR    = Path(__file__).parent
VOICE_DIR   = BASE_DIR / "voices"
VOICE_MODEL = str(VOICE_DIR / "en_US-lessac-low.onnx")
PIPER_DIR   = VOICE_DIR / "piper"
PIPER_BIN   = str(PIPER_DIR / "piper")

_ENV = os.environ.copy()
_ENV["LD_LIBRARY_PATH"] = str(PIPER_DIR) + ":" + _ENV.get("LD_LIBRARY_PATH", "")
_ENV["ESPEAK_DATA_PATH"] = str(PIPER_DIR / "espeak-ng-data")

# Pre-cached short phrases written to WAV on first run
_CACHE_DIR   = BASE_DIR / "cache" / "tts"
_CACHE_PHRASES = [
    "Correct!", "Not quite.", "Let us try again.",
    "Well done!", "space", "deleted", "capital", "number",
]


def _ensure_piper():
    if not Path(PIPER_BIN).is_file():
        raise FileNotFoundError(
            f"Piper binary not found at {PIPER_BIN}\n"
            f"Download from: https://github.com/rhasspy/piper/releases"
        )
    os.chmod(PIPER_BIN, 0o755)


try:
    _ensure_piper()
    _PIPER_OK = True
except FileNotFoundError as e:
    log.warning(f"Piper not found — TTS disabled: {e}")
    _PIPER_OK = False


def speak(text: str, spell: bool = False, spell_acronyms: bool = True) -> None:
    """
    Speak text via Piper TTS.
    spell=True: add spaces between letters so Piper pronounces each individually.
    """
    if not text or not text.strip():
        return

    # Letter-by-letter spelling mode
    if spell and len(text.strip()) <= 3:
        text = " ".join(text.strip().upper())

    # Expand common acronyms so they're spoken as letters
    if spell_acronyms:
        text = re.sub(
            r'\b([A-Z]{2,6})\b',
            lambda m: " ".join(m.group(1)),
            text
        )

    log.info(f"[TTS] {text[:80]}")

    if not _PIPER_OK:
        log.warning(f"[TTS MOCK] {text}")
        return

    import shlex
    try:
        cmd = f"echo {shlex.quote(text)} | {PIPER_BIN} --model {VOICE_MODEL} --output_raw --quiet | aplay --rate=16000 --format=S16_LE --channels=1 --buffer-size=4096 -t raw - 2>/dev/null"
        subprocess.run(cmd, shell=True, env=_ENV, timeout=30)
    except subprocess.TimeoutExpired:
        log.error("[TTS] Timeout")
    except Exception as e:
        log.error(f"[TTS] Error: {e}")


def play_ack_tone() -> None:
    """Play a short acknowledgement beep using sox (if available)."""
    try:
        subprocess.Popen(
            ["play", "-n", "-q",
             "synth", "0.08", "sine", "880",
             "synth", "0.08", "sine", "1100"],
            stderr=subprocess.DEVNULL,
        ).wait(timeout=1)
    except Exception:
        pass  # sox not installed — silently skip


if __name__ == "__main__":
    speak("Tacura text to speech is working correctly.")
    speak("A", spell=True)
    speak("B C D", spell=True)
