"""
notes.py — Tacura v3.0 Note-Making Module

User types in Braille using the chord keyboard.
Notes are saved as plain-text files on the SD card.
Notes can be read back letter-by-letter on the haptic cell + TTS.

File storage: /home/pi/tacura/data/notes/note_YYYYMMDD_HHMMSS.txt
"""

import os
import time
import datetime
import logging
from pathlib import Path

log = logging.getLogger("tacura.notes")

NOTES_DIR = Path("/home/pi/tacura/data/notes")


def _ensure_dir():
    NOTES_DIR.mkdir(parents=True, exist_ok=True)


def save_note(text: str) -> Path:
    """Save text as a new note file. Returns the file path."""
    _ensure_dir()
    ts   = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    path = NOTES_DIR / f"note_{ts}.txt"
    path.write_text(text.strip(), encoding="utf-8")
    log.info(f"Note saved: {path} ({len(text)} chars)")
    return path


def list_notes() -> list[Path]:
    """Return notes sorted newest-first."""
    _ensure_dir()
    return sorted(NOTES_DIR.glob("note_*.txt"), reverse=True)


def load_note(index: int = 0) -> str | None:
    """Load note by recency index (0 = most recent)."""
    notes = list_notes()
    if not notes or index >= len(notes):
        return None
    return notes[index].read_text(encoding="utf-8")


def delete_note(index: int = 0) -> bool:
    """Delete note by recency index. Returns True if deleted."""
    notes = list_notes()
    if not notes or index >= len(notes):
        return False
    notes[index].unlink()
    log.info(f"Note deleted: {notes[index]}")
    return True


# ── Note-taking session ───────────────────────────────────────────────────────

class NoteSession:
    """
    Manages an active note-taking session.
    Caller feeds KeyEvents from TacuraKeyboard into handle().
    Enter = save note. Mode = cancel.
    """

    def __init__(self, speak_fn, display_fn, tts_fn=None):
        """
        speak_fn(text)         — TTS playback
        display_fn(letter)     — send letter to Braille cell
        """
        self._speak   = speak_fn
        self._display = display_fn
        self._buf: list[str] = []
        self._cap_next = False
        self._num_next = False

    def start(self):
        self._buf.clear()
        self._cap_next = False
        self._num_next = False
        self._speak("Note mode. Type in Braille. Enter saves. Mode cancels.")

    def handle_char(self, ch: str) -> str | None:
        """
        Process a typed character.
        Returns the resolved character added to buffer, or None.
        """
        # Number mode: a-j → 1-0
        if self._num_next and ch.isalpha():
            digit_map = {
                'a':'1','b':'2','c':'3','d':'4','e':'5',
                'f':'6','g':'7','h':'8','i':'9','j':'0'
            }
            ch = digit_map.get(ch, ch)
            self._num_next = False

        # Capital mode
        if self._cap_next:
            ch = ch.upper()
            self._cap_next = False

        self._buf.append(ch)
        self._display(ch.upper())         # echo to haptic cell
        self._speak(ch, spell=True)       # speak the letter
        return ch

    def handle_space(self):
        self._buf.append(' ')
        self._display_clear()
        self._speak("space")

    def handle_back(self):
        if self._buf:
            removed = self._buf.pop()
            self._speak(f"deleted {removed}")
        else:
            self._speak("buffer empty")

    def handle_cap_toggle(self):
        self._cap_next = True
        self._speak("capital")

    def handle_num_toggle(self):
        self._num_next = True
        self._speak("number")

    def handle_enter(self) -> str | None:
        """Save the note. Returns saved text or None if empty."""
        text = ''.join(self._buf).strip()
        if not text:
            self._speak("Nothing to save.")
            return None
        path = save_note(text)
        word_count = len(text.split())
        self._speak(f"Note saved. {word_count} word{'s' if word_count != 1 else ''}.")
        self._buf.clear()
        return text

    def current_text(self) -> str:
        return ''.join(self._buf)

    def _display_clear(self):
        try:
            self._display('CLEAR')
        except Exception:
            pass
