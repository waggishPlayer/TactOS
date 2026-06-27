"""
keyboard.py — Tacura v3.0 GPIO Chord Reader

Handles all 10 keys wired directly to Raspberry Pi GPIO.
Runs a background polling thread and posts events to a queue.

PIN MAP (from hardware spec):
  Dot1 → GPIO 5   Dot2 → GPIO 6   Dot3 → GPIO 13
  Dot4 → GPIO 19  Dot5 → GPIO 26  Dot6 → GPIO 21
  Space → GPIO 20  Enter → GPIO 16  Backspace → GPIO 12
  Mode  → GPIO 25

CHORD LOGIC:
  - Dot keys (1-6): release-triggered. Accumulate all pressed dots,
    fire the character when ALL dot keys are released simultaneously.
  - Space / Enter / Backspace / Mode: fire on press (debounced).
  - If Mode is held while pressing dot keys → sends MODE_CHORD event
    instead of a regular character (used for shortcuts).
"""

import time
import queue
import threading
import logging

log = logging.getLogger("tacura.keyboard")

# ── GPIO pin map ─────────────────────────────────────────────────────────────
DOT_PINS   = [5, 6, 13, 19, 26, 21]   # Dot1..Dot6
SPACE_PIN  = 20
ENTER_PIN  = 16
BACK_PIN   = 12
MODE_PIN   = 25

DEBOUNCE_MS = 60       # ms — minimum time between function-key events
CHORD_SETTLE_MS = 40   # ms — wait after first dot pressed before sampling

# ── Event types ───────────────────────────────────────────────────────────────
class Key:
    # Chord events (dot keys)
    CHAR      = "CHAR"     # data = lowercase letter or digit
    # Function keys
    SPACE     = "SPACE"
    ENTER     = "ENTER"
    BACK      = "BACK"
    MODE      = "MODE"     # mode button tapped
    # Mode + dot shortcut
    MODE_CHORD = "MODE_CHORD"  # data = chord mask int (used for shortcuts)

class KeyEvent:
    def __init__(self, kind: str, data=None):
        self.kind = kind
        self.data = data
    def __repr__(self):
        return f"KeyEvent({self.kind!r}, {self.data!r})"

# ── Braille chord → character lookup ─────────────────────────────────────────
# Bit mask: bit0=dot1, bit1=dot2, ..., bit5=dot6
CHORD_MAP = {
    0b000001: 'a', 0b000011: 'b', 0b001001: 'c', 0b011001: 'd',
    0b010001: 'e', 0b001011: 'f', 0b011011: 'g', 0b010011: 'h',
    0b001010: 'i', 0b011010: 'j', 0b000101: 'k', 0b000111: 'l',
    0b001101: 'm', 0b011101: 'n', 0b010101: 'o', 0b001111: 'p',
    0b011111: 'q', 0b010111: 'r', 0b001110: 's', 0b011110: 't',
    0b100101: 'u', 0b100111: 'v', 0b101010: 'w', 0b101101: 'x',
    0b111101: 'y', 0b110101: 'z',
    # Numbers (after number indicator — handled by caller)
    0b100001: '1', 0b100011: '2', 0b101001: '3', 0b111001: '4',
    0b110001: '5', 0b101011: '6', 0b111011: '7', 0b110011: '8',
    0b101010: '9', 0b111010: '0',
}


class TacuraKeyboard:
    """
    Reads all 10 GPIO keys and posts KeyEvent objects to self.events.
    Works with RPi.GPIO (real Pi) or falls back to a mock for dev/testing.
    """

    def __init__(self):
        self.events: queue.Queue[KeyEvent] = queue.Queue()
        self._running = True
        self._gpio_ok  = False

        try:
            import RPi.GPIO as GPIO
            self._GPIO = GPIO
            self._setup_gpio()
            self._gpio_ok = True
            log.info("GPIO keyboard: initialized")
        except (ImportError, RuntimeError) as e:
            log.warning(f"GPIO not available ({e}) — keyboard in mock mode")

        self._thread = threading.Thread(target=self._poll_loop, daemon=True)
        self._thread.start()

    # ── GPIO setup ──────────────────────────────────────────────────────────

    def _setup_gpio(self):
        GPIO = self._GPIO
        GPIO.setmode(GPIO.BCM)
        GPIO.setwarnings(False)
        all_pins = DOT_PINS + [SPACE_PIN, ENTER_PIN, BACK_PIN, MODE_PIN]
        for pin in all_pins:
            GPIO.setup(pin, GPIO.IN, pull_up_down=GPIO.PUD_UP)
            # LOW = pressed (active-low with pull-up)

    def _read_pin(self, pin: int) -> bool:
        """Returns True if key is currently pressed."""
        return self._GPIO.input(pin) == self._GPIO.LOW

    # ── Background poll loop ─────────────────────────────────────────────────

    def _poll_loop(self):
        if not self._gpio_ok:
            return  # mock mode — events posted externally via inject()

        last_func_time = {SPACE_PIN: 0, ENTER_PIN: 0, BACK_PIN: 0, MODE_PIN: 0}
        chord_mask     = 0
        any_dot_down   = False
        mode_held      = False

        while self._running:
            now = time.time()

            # ── Mode key ─────────────────────────────────────────
            mode_pressed = self._read_pin(MODE_PIN)
            if mode_pressed and not mode_held:
                mode_held = True
            elif not mode_pressed and mode_held:
                # Mode released without a dot chord → plain MODE tap
                if chord_mask == 0:
                    t = last_func_time[MODE_PIN]
                    if now - t > DEBOUNCE_MS / 1000:
                        self.events.put(KeyEvent(Key.MODE))
                        last_func_time[MODE_PIN] = now
                mode_held = False

            # ── Dot keys (chord detection) ────────────────────────
            new_mask = 0
            for i, pin in enumerate(DOT_PINS):
                if self._read_pin(pin):
                    new_mask |= (1 << i)

            if new_mask != 0:
                chord_mask |= new_mask   # accumulate
                any_dot_down = True
            else:
                if any_dot_down:
                    # All dots released → FIRE
                    time.sleep(CHORD_SETTLE_MS / 1000)  # let signal settle
                    ch = CHORD_MAP.get(chord_mask)
                    if mode_held:
                        self.events.put(KeyEvent(Key.MODE_CHORD, chord_mask))
                    elif ch:
                        self.events.put(KeyEvent(Key.CHAR, ch))
                    else:
                        log.debug(f"Unknown chord mask: {chord_mask:06b}")
                    chord_mask   = 0
                    any_dot_down = False

            # ── Function keys (debounced, fire on press) ──────────
            for pin, kind in [
                (SPACE_PIN, Key.SPACE),
                (ENTER_PIN, Key.ENTER),
                (BACK_PIN,  Key.BACK),
            ]:
                if self._read_pin(pin):
                    if now - last_func_time[pin] > DEBOUNCE_MS / 1000:
                        self.events.put(KeyEvent(kind))
                        last_func_time[pin] = now
                        # wait for release to avoid repeats
                        while self._read_pin(pin) and self._running:
                            time.sleep(0.01)

            time.sleep(0.005)  # 5ms poll tick

    # ── Public helpers ───────────────────────────────────────────────────────

    def inject(self, kind: str, data=None):
        """Manually inject an event (for testing without hardware)."""
        self.events.put(KeyEvent(kind, data))

    def get(self, timeout: float = 0.1) -> KeyEvent | None:
        """Non-blocking get from event queue."""
        try:
            return self.events.get(timeout=timeout)
        except queue.Empty:
            return None

    def stop(self):
        self._running = False
        if self._gpio_ok:
            self._GPIO.cleanup()


# ── Text buffer ───────────────────────────────────────────────────────────────

class TextBuffer:
    """Thread-safe typed text accumulator."""

    def __init__(self):
        self._lock = threading.Lock()
        self._chars: list[str] = []
        self._num_mode = False  # next chord is a digit

    def handle(self, ev: KeyEvent) -> str | None:
        """
        Process a KeyEvent and return the character added (if any),
        or None for delete/space/etc.
        """
        with self._lock:
            if ev.kind == Key.CHAR:
                ch = ev.data
                if self._num_mode:
                    # remap a-j → 1-0
                    digit_map = {
                        'a':'1','b':'2','c':'3','d':'4','e':'5',
                        'f':'6','g':'7','h':'8','i':'9','j':'0'
                    }
                    ch = digit_map.get(ch, ch)
                    self._num_mode = False
                self._chars.append(ch)
                return ch

            elif ev.kind == Key.SPACE:
                self._chars.append(' ')
                return ' '

            elif ev.kind == Key.BACK:
                if self._chars:
                    self._chars.pop()
                return None  # deletion

        return None

    def text(self) -> str:
        with self._lock:
            return ''.join(self._chars)

    def clear(self):
        with self._lock:
            self._chars.clear()
            self._num_mode = False

    def __len__(self):
        with self._lock:
            return len(self._chars)
