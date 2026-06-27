"""
quiz.py — Tacura v3.0 Gamified Learning

GAME LOOP:
  1. Device DISPLAYS a Braille letter on the haptic cell (no voice hint).
  2. User has to TYPE the correct letter using the chord keyboard.
  3. Immediate haptic + audio feedback.
  4. Streak counter, score, and level advancement are tracked.

LEVELS:
  Level 1: A-E   (5 letters)
  Level 2: A-J   (10 letters)
  Level 3: A-Z   (26 letters)
  Level 4: A-Z + common words (THE, AND, FOR, WITH, THIS)
  Level 5: Numbers 0-9

Scoring:
  +10 pts for correct on first try
  +5  pts for correct on second try
  +0  pts after that (but still advances)
  Streak multiplier: 1x / 2x / 3x (at 3/5/10 correct streak)
"""

import random
import logging
import time

log = logging.getLogger("tacura.quiz")

# ── Curriculum ────────────────────────────────────────────────────────────────
LEVELS = {
    1: list("ABCDE"),
    2: list("ABCDEFGHIJ"),
    3: list("ABCDEFGHIJKLMNOPQRSTUVWXYZ"),
    4: list("ABCDEFGHIJKLMNOPQRSTUVWXYZ") + ["THE", "AND", "FOR", "WITH"],
    5: list("1234567890"),
}

LEVEL_NAMES = {
    1: "Beginner — A to E",
    2: "Elementary — A to J",
    3: "Intermediate — Full alphabet",
    4: "Advanced — Words",
    5: "Numbers — 0 to 9",
}

LEVEL_PASS_SCORE = {1: 30, 2: 60, 3: 120, 4: 200, 5: 80}


class QuizSession:
    """
    Stateful quiz game session.

    Usage:
        q = QuizSession(profile, speak_fn, display_fn)
        q.start()
        loop:
            ev = keyboard.get()
            result = q.handle_chord(ev.data)  # pass typed letter
    """

    def __init__(self, profile: dict, speak_fn, display_fn, clear_fn):
        self._profile  = profile
        self._speak    = speak_fn
        self._display  = display_fn   # display_fn(letter_or_str)
        self._clear    = clear_fn     # clear_fn()

        self._level    = max(1, min(5, profile.get("quiz_level", 1)))
        self._score    = profile.get("quiz_score", 0)
        self._streak   = 0
        self._best_streak = profile.get("quiz_best_streak", 0)

        self._current_target: str = ""
        self._attempt: int = 0
        self._total_q  = 0
        self._correct  = 0
        self._pool: list[str] = []
        self._done = False

    # ── Game flow ─────────────────────────────────────────────────────────────

    def start(self):
        letters = LEVELS[self._level]
        self._pool = letters.copy()
        random.shuffle(self._pool)

        level_name = LEVEL_NAMES[self._level]
        self._speak(
            f"Quiz mode. Level {self._level}: {level_name}. "
            f"Score: {self._score}. "
            f"I will ask for a letter. You type it in Braille. Let's go."
        )
        time.sleep(0.5)
        self._next_question()

    def _next_question(self):
        if not self._pool:
            # Refill and shuffle
            self._pool = LEVELS[self._level].copy()
            random.shuffle(self._pool)

        self._current_target = self._pool.pop()
        self._attempt = 0

        # Clear display and give voice hint
        self._clear()
        
        if len(self._current_target) == 1:
            self._speak(f"Make the letter {self._current_target}")
        else:
            self._speak(f"Make the word {self._current_target}")

        log.info(f"Quiz: asking for '{self._current_target}'")

    def handle_chord(self, typed: str) -> dict:
        """
        Call this with the letter/string the user typed.
        Returns a result dict:
          {correct: bool, points: int, streak: int, score: int,
           level_up: bool, target: str, typed: str}
        """
        typed_upper  = typed.upper()
        target_upper = self._current_target.upper()
        self._attempt += 1
        self._total_q  += 1

        is_correct = (typed_upper == target_upper)

        if is_correct:
            self._correct += 1
            self._streak  += 1
            self._best_streak = max(self._streak, self._best_streak)

            # Multiplier
            mult = 1
            if self._streak >= 10: mult = 3
            elif self._streak >= 5: mult = 2
            elif self._streak >= 3: mult = 2

            pts = (10 if self._attempt == 1 else 5) * mult
            self._score += pts

            # Haptic feedback: flash all dots (all-up = "correct")
            self._display("ALL_UP")
            time.sleep(0.25)
            self._clear()

            feedback = f"Correct! {pts} points."
            if self._streak == 3:
                feedback += " Three in a row!"
            elif self._streak == 5:
                feedback += " Five streak! Double points!"
            elif self._streak == 10:
                feedback += " Ten streak! Triple points!"

            self._speak(feedback)

        else:
            self._streak = 0

            if self._attempt == 1:
                # First wrong attempt — give a second chance, tell them the letter
                self._speak(f"Not quite. That was {typed_upper}. The correct answer is {target_upper}. Try once more.")
                self._display(self._current_target)
            else:
                # Second wrong attempt — move on
                self._speak(f"The letter was {target_upper}. Let us continue.")

        # Check for level-up
        level_up = False
        if self._score >= LEVEL_PASS_SCORE.get(self._level, 999) and self._level < 5:
            self._level += 1
            level_up = True
            self._profile["quiz_level"] = self._level
            self._speak(
                f"Excellent! You have reached Level {self._level}: "
                f"{LEVEL_NAMES[self._level]}. Well done!"
            )
            # Reset pool for new level
            self._pool = LEVELS[self._level].copy()
            random.shuffle(self._pool)

        # Save progress
        self._profile["quiz_score"]        = self._score
        self._profile["quiz_level"]        = self._level
        self._profile["quiz_best_streak"]  = self._best_streak

        result = {
            "correct":    is_correct,
            "points":     pts if is_correct else 0,
            "streak":     self._streak,
            "score":      self._score,
            "level":      self._level,
            "level_up":   level_up,
            "target":     self._current_target,
            "typed":      typed_upper,
            "accuracy":   round(self._correct / self._total_q * 100) if self._total_q else 0,
        }

        if is_correct or self._attempt >= 2:
            time.sleep(0.4)
            self._next_question()

        return result

    def status(self) -> str:
        acc = round(self._correct / self._total_q * 100) if self._total_q else 0
        return (
            f"Level {self._level}. Score {self._score}. "
            f"Streak {self._streak}. Accuracy {acc} percent."
        )

    def stop(self):
        """Call when exiting quiz — returns summary string."""
        acc = round(self._correct / self._total_q * 100) if self._total_q else 0
        msg = (
            f"Quiz ended. Final score: {self._score}. "
            f"Accuracy: {acc} percent. "
            f"Best streak: {self._best_streak}."
        )
        self._speak(msg)
        return msg
