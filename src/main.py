"""
main.py — Tacura v3.0

MODE SYSTEM (Mode button cycles through):
  LEARN  → Guided learning (display letter, press Enter to advance/go back)
  QUIZ   → Gamified typing quiz (see letter, chord it back)
  NOTES  → Note-making with chord keyboard
  WEB    → Web search (chord query, Enter to search, Mode:Next to advance)
  READ   → Read back saved notes

KEYBOARD (GPIO — all on Pi):
  Dot1..6  = chord keys (release-triggered)
  Space    = space character / in menus: repeat TTS
  Enter    = confirm / next / search
  Back     = delete / previous
  Mode     = cycle modes (short press) / mode shortcuts (hold + dot)

MODE SHORTCUTS (Mode held + dot chord):
  Mode + A chord = announce current status
  Mode + B chord = battery/uptime info
  Mode + C chord = clear/restart current mode
"""

import os
import sys
import time
import signal
import logging
import datetime
from pathlib import Path

# ── Logging ──────────────────────────────────────────────────────────────────
LOG_PATH = Path(__file__).parent / "logs" / "tacura-v3.log"
LOG_PATH.parent.mkdir(exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(name)s %(levelname)s  %(message)s",
    handlers=[
        logging.FileHandler(LOG_PATH),
        logging.StreamHandler(sys.stdout),
    ],
)
log = logging.getLogger("tacura.main")

# ── Imports ───────────────────────────────────────────────────────────────────
from keyboard     import TacuraKeyboard, Key, KeyEvent, TextBuffer
from arduino_bridge import BrailleBridge
from braille_map  import BRAILLE_MAP
from state        import load_profile, save_profile
from tts          import speak
from notes        import NoteSession, list_notes, load_note
from quiz         import QuizSession
from web_agent    import WebAgent
from sync         import push_session, push_event

ALPHABET = sorted([k for k in BRAILLE_MAP if len(k) == 1 and k.isalpha()])

# ── Mode constants ────────────────────────────────────────────────────────────
MODES = ["LEARN", "QUIZ", "NOTES", "WEB", "READ"]

# ── Globals ───────────────────────────────────────────────────────────────────
_bridge: BrailleBridge | None = None
_profile: dict = {}
_kb: TacuraKeyboard | None = None
_session_start = time.time()
_session_stats = {
    "mode": "learn", "letters_practiced": 0,
    "notes_saved": 0, "web_searches": 0,
}


def _shutdown(sig=None, frame=None):
    log.info("Shutting down Tacura v3")
    _session_stats["duration_s"] = int(time.time() - _session_start)
    push_session(_profile, _session_stats)
    save_profile(_profile)
    if _bridge:
        _bridge.clear()
        _bridge.close()
    speak("Goodbye.")
    sys.exit(0)


signal.signal(signal.SIGTERM, _shutdown)
signal.signal(signal.SIGINT,  _shutdown)


# ── Display helpers ───────────────────────────────────────────────────────────

def display(ch: str):
    """Send a letter or command to the Braille cell."""
    if not _bridge:
        return
    if ch == "CLEAR":
        _bridge.clear()
    elif ch == "ALL_UP":
        _bridge.all_up()
    elif len(ch) == 1 and ch.isalpha():
        _bridge.send_letter(ch.upper())
    elif len(ch) == 6 and all(c in "01" for c in ch):
        _bridge.send_raw_pattern(ch)


def display_stream(text: str, letter_gap: float = 0.7):
    """Stream text letter-by-letter to haptic cell. Interruptible."""
    for ch in text.upper():
        if ch.isalpha():
            display(ch)
            time.sleep(letter_gap)
        elif ch == " ":
            display("CLEAR")
            time.sleep(0.4)
    display("CLEAR")


# ── LEARN MODE ────────────────────────────────────────────────────────────────

def run_learn(profile: dict) -> None:
    """
    Guided learning. Enter = next letter. Back = previous letter.
    Space = repeat TTS. Mode = exit.
    """
    idx = profile.get("current_letter_index", 0) % len(ALPHABET)
    letter = ALPHABET[idx]
    display(letter)
    speak(
        f"Guided learning. Showing letter {letter}. "
        "Enter to advance. Back to go back. Space to repeat."
    )

    while True:
        ev = _kb.get(timeout=0.1)
        if ev is None:
            continue

        if ev.kind == Key.MODE:
            return  # exit to mode selector

        elif ev.kind == Key.MODE_CHORD:
            _handle_shortcut(ev.data, profile)

        elif ev.kind == Key.ENTER:
            idx = (idx + 1) % len(ALPHABET)
            profile["current_letter_index"] = idx
            save_profile(profile)
            letter = ALPHABET[idx]
            display(letter)
            speak(f"Letter {letter}.")
            _session_stats["letters_practiced"] += 1
            push_event("letter_advanced", {"letter": letter})

        elif ev.kind == Key.BACK:
            idx = (idx - 1) % len(ALPHABET)
            profile["current_letter_index"] = idx
            save_profile(profile)
            letter = ALPHABET[idx]
            display(letter)
            speak(f"Letter {letter}.")

        elif ev.kind == Key.SPACE:
            speak(f"Letter {letter}.")

        elif ev.kind == Key.CHAR:
            # User tried to type the letter — give feedback
            typed = ev.data.upper()
            if typed == letter:
                speak(f"Correct! {letter}.")
                _session_stats["letters_practiced"] += 1
            else:
                speak(f"You typed {typed}. The displayed letter is {letter}.")


# ── QUIZ MODE ─────────────────────────────────────────────────────────────────

def run_quiz(profile: dict) -> None:
    quiz = QuizSession(profile, speak, display, lambda: display("CLEAR"))
    quiz.start()

    while True:
        ev = _kb.get(timeout=0.1)
        if ev is None:
            continue

        if ev.kind == Key.MODE:
            msg = quiz.stop()
            push_event("quiz_ended", {
                "score": profile.get("quiz_score", 0),
                "level": profile.get("quiz_level", 1),
            })
            save_profile(profile)
            return

        elif ev.kind == Key.MODE_CHORD:
            _handle_shortcut(ev.data, profile)

        elif ev.kind == Key.CHAR:
            result = quiz.handle_chord(ev.data)
            push_event(
                "quiz_correct" if result["correct"] else "quiz_wrong",
                {"letter": result["target"], "typed": result["typed"],
                 "streak": result["streak"], "score": result["score"]},
            )
            save_profile(profile)

        elif ev.kind == Key.SPACE:
            speak(quiz.status())

        elif ev.kind == Key.ENTER:
            speak("Press a dot chord to answer.")

        elif ev.kind == Key.BACK:
            speak(f"Current target is displayed on the cell.")


# ── NOTES MODE ────────────────────────────────────────────────────────────────

def run_notes(profile: dict) -> None:
    session = NoteSession(speak, display)
    session.start()
    cap_pending = False

    while True:
        ev = _kb.get(timeout=0.1)
        if ev is None:
            continue

        if ev.kind == Key.MODE:
            speak("Exiting note mode.")
            return

        elif ev.kind == Key.MODE_CHORD:
            _handle_shortcut(ev.data, profile)

        elif ev.kind == Key.CHAR:
            if cap_pending:
                ev = KeyEvent(Key.CHAR, ev.data.upper())
                cap_pending = False
            session.handle_char(ev.data)

        elif ev.kind == Key.SPACE:
            session.handle_space()

        elif ev.kind == Key.BACK:
            session.handle_back()

        elif ev.kind == Key.ENTER:
            saved = session.handle_enter()
            if saved:
                _session_stats["notes_saved"] += 1
                push_event("note_saved", {"length": len(saved), "preview": saved[:30]})
                save_profile(profile)
                return  # go back to mode selector after saving


# ── WEB MODE ──────────────────────────────────────────────────────────────────

def run_web(profile: dict) -> None:
    try:
        agent = WebAgent()
    except EnvironmentError:
        speak("Web mode needs a Groq API key. Please set GROQ_API_KEY.")
        return

    speak(
        "Web search mode. Type your query using the chord keyboard. "
        "Enter to search. Mode to exit."
    )

    buf = TextBuffer()
    results: list[str] = []
    result_idx = 0
    searching = False

    while True:
        ev = _kb.get(timeout=0.1)
        if ev is None:
            continue

        if ev.kind == Key.MODE:
            return

        elif ev.kind == Key.MODE_CHORD:
            _handle_shortcut(ev.data, profile)

        # ── Typing phase ──
        elif ev.kind == Key.CHAR and not searching and not results:
            ch = buf.handle(ev)
            if ch:
                display(ch.upper())
                speak(ch, spell=True)

        elif ev.kind == Key.SPACE and not searching and not results:
            buf.handle(ev)
            display("CLEAR")

        elif ev.kind == Key.BACK and not searching and not results:
            buf.handle(ev)
            speak("deleted")

        # ── Submit search ──
        elif ev.kind == Key.ENTER and not searching and not results:
            query = buf.text().strip()
            if not query:
                speak("Please type a query first.")
                continue
            speak(f"Searching for {query}. Please wait.")
            searching = True
            _session_stats["web_searches"] += 1

            _result_holder = []

            def on_done(sentences):
                nonlocal results, searching, result_idx
                results    = sentences or ["Search failed. Try again."]
                result_idx = 0
                searching  = False
                speak("Results ready. Press Enter to hear, Mode:Next for next sentence.")
                push_event("web_search", {"query": query, "results": len(results)})

            agent.search_async(query, on_done)

        # ── Reading results ──
        elif ev.kind == Key.ENTER and results:
            if result_idx < len(results):
                sentence = results[result_idx]
                speak(sentence)
                display_stream(sentence, letter_gap=0.55)

        elif ev.kind == Key.SPACE and results:
            # Repeat current sentence
            if result_idx < len(results):
                speak(results[result_idx])

        elif ev.kind == Key.BACK and results:
            # Next sentence
            result_idx = (result_idx + 1) % len(results)
            speak(f"Sentence {result_idx + 1} of {len(results)}.")
            if result_idx < len(results):
                speak(results[result_idx])

        elif ev.kind == Key.MODE_CHORD and results:
            # Mode + any chord = new search
            buf.clear()
            results = []
            result_idx = 0
            speak("New search. Type your query.")


# ── READ MODE (read back saved notes) ─────────────────────────────────────────

def run_read(profile: dict) -> None:
    notes = list_notes()
    if not notes:
        speak("No saved notes. Go to Notes mode to write some.")
        return

    speak(f"Read mode. You have {len(notes)} note{'s' if len(notes) != 1 else ''}. Enter to read the latest. Back for older notes. Mode to exit.")
    idx = 0

    while True:
        ev = _kb.get(timeout=0.1)
        if ev is None:
            continue

        if ev.kind == Key.MODE:
            return

        elif ev.kind == Key.ENTER:
            text = load_note(idx)
            if text:
                speak(f"Note {idx + 1}: {text}")
                display_stream(text)
            else:
                speak("No note at that index.")

        elif ev.kind == Key.BACK:
            idx = min(idx + 1, len(notes) - 1)
            speak(f"Note {idx + 1} of {len(notes)}.")

        elif ev.kind == Key.SPACE:
            idx = max(idx - 1, 0)
            speak(f"Note {idx + 1} of {len(notes)}.")


# ── Mode shortcut handler ─────────────────────────────────────────────────────

def _handle_shortcut(mask: int, profile: dict):
    """Mode + chord = shortcut. A=status, B=time, C=restart."""
    from keyboard import CHORD_MAP
    ch = CHORD_MAP.get(mask, "")
    if ch == 'a':
        quiz_l = profile.get("quiz_level", 1)
        quiz_s = profile.get("quiz_score", 0)
        idx    = profile.get("current_letter_index", 0)
        letter = ALPHABET[idx % len(ALPHABET)]
        speak(f"Status: Quiz level {quiz_l}, score {quiz_s}. Learn position: {letter}.")
    elif ch == 'b':
        now = datetime.datetime.now().strftime("%H %M")
        speak(f"Time: {now}.")
    elif ch == 'c':
        speak("Restarting current mode.")


# ── Main ──────────────────────────────────────────────────────────────────────

def main():
    global _bridge, _profile, _kb

    log.info("=" * 60)
    log.info("Tacura v3.0 starting")

    _profile = load_profile()

    # Keyboard (GPIO)
    _kb = TacuraKeyboard()
    log.info("Keyboard: initialized")

    # Arduino bridge (display)
    try:
        _bridge = BrailleBridge()
        log.info("Braille display: connected")
    except Exception as e:
        log.warning(f"Display unavailable: {e}")
        _bridge = None
        speak("Braille display not connected. Audio-only mode.")

    mode_idx = 0
    mode_fns = {
        "LEARN": run_learn,
        "QUIZ":  run_quiz,
        "NOTES": run_notes,
        "WEB":   run_web,
        "READ":  run_read,
    }

    # Greeting
    speak(
        f"Welcome back, {_profile.get('user_name', 'Student')}. "
        f"Quiz level {_profile.get('quiz_level', 1)}. "
        "Press Mode to change modes. Starting in guided learning."
    )

    while True:
        current_mode = MODES[mode_idx]
        _session_stats["mode"] = current_mode.lower()
        log.info(f"Entering mode: {current_mode}")

        try:
            mode_fns[current_mode](_profile)
        except Exception as e:
            log.exception(f"Error in {current_mode} mode: {e}")
            speak(f"An error occurred. Returning to mode selection.")

        # After returning from a mode, advance to next
        mode_idx = (mode_idx + 1) % len(MODES)
        next_mode = MODES[mode_idx]
        speak(f"Mode: {next_mode.lower()}. Press Mode to skip.")
        time.sleep(0.3)

        # Let user press Mode again to skip, or wait 3s and enter
        ev = _kb.get(timeout=3.0)
        if ev and ev.kind == Key.MODE:
            mode_idx = (mode_idx + 1) % len(MODES)
            next_mode = MODES[mode_idx]
            speak(f"Mode: {next_mode.lower()}.")
            time.sleep(0.5)


if __name__ == "__main__":
    main()
