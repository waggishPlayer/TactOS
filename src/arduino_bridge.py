"""
arduino_bridge.py — Tacura v3.0

Serial bridge to Arduino (Braille display output only).
In v3, ALL button input is on Pi GPIO via keyboard.py.
Arduino is now a pure OUTPUT slave — just drives the 6 servos.

Protocol Pi → Arduino:
  "A\n"      display letter A and HOLD
  "CLEAR\n"  lower all dots
  "TEST\n"   self-test (all up, then down)
  "111111\n" raw 6-bit pattern
  "UP\n"     raise all 6 dots (correct-answer flash)
"""

import time
import serial
import serial.tools.list_ports
import logging

log = logging.getLogger("tacura.bridge")

BAUD    = 9600
TIMEOUT = 0.05


def _find_port() -> str:
    candidates = ["/dev/ttyACM0", "/dev/ttyACM1", "/dev/ttyUSB0", "/dev/ttyUSB1"]
    for p in serial.tools.list_ports.comports():
        if p.vid in (0x2341, 0x1A86, 0x0403, 0x10C4):
            candidates.insert(0, p.device)
    for p in candidates:
        try:
            s = serial.Serial(p, BAUD, timeout=TIMEOUT)
            s.close()
            return p
        except serial.SerialException:
            continue
    raise IOError(
        "No Arduino found. Check USB cable and run:\n"
        "  sudo usermod -a -G dialout pi && reboot"
    )


class BrailleBridge:
    def __init__(self):
        port = _find_port()
        log.info(f"Connecting to Arduino on {port}...")
        self.ser = serial.Serial(port, BAUD, timeout=TIMEOUT)
        time.sleep(2.0)
        self.ser.reset_input_buffer()
        self.ser.reset_output_buffer()

        # Wait for READY handshake
        deadline = time.time() + 5.0
        while time.time() < deadline:
            if self.ser.in_waiting:
                line = self.ser.readline().decode("utf-8", errors="replace").strip()
                if line == "READY":
                    log.info("Arduino handshake OK")
                    break
        else:
            log.warning("No READY received — continuing anyway")

        self.ser.reset_input_buffer()

    # ── Display commands ─────────────────────────────────────────────────────

    def send_letter(self, letter: str):
        """Display a single letter and hold."""
        ch = letter.strip().upper()
        if len(ch) == 1 and ch.isalpha():
            self._write(ch)

    def send_raw_pattern(self, bits: str):
        """Send 6-bit pattern e.g. '100100'."""
        if len(bits) == 6 and all(c in "01" for c in bits):
            self._write(bits)

    def clear(self):
        self._write("CLEAR")

    def all_up(self):
        """Raise all 6 dots — used for 'correct answer' flash."""
        self._write("UP")

    def self_test(self):
        self._write("TEST")

    def _write(self, cmd: str):
        try:
            self.ser.write(f"{cmd}\n".encode("utf-8"))
            self.ser.flush()
        except serial.SerialException as e:
            log.error(f"Serial write error: {e}")

    # ── Legacy compat (v1/v2 used this for button reading) ───────────────────

    def check_for_button(self) -> bool:
        """
        Drain serial buffer and check for BUTTON message.
        In v3 the keyboard is on Pi GPIO, so this should rarely trigger.
        Kept for backward compat.
        """
        found = False
        while self.ser.in_waiting > 0:
            try:
                line = self.ser.readline().decode("utf-8", errors="replace").strip()
                if line == "BUTTON":
                    found = True
            except Exception:
                break
        return found

    def wait_for_button(self, timeout_s: float = 10.0) -> bool:
        """Legacy — in v3, use keyboard.py instead."""
        deadline = time.time() + timeout_s
        while time.time() < deadline:
            if self.check_for_button():
                return True
            time.sleep(0.04)
        return False

    def close(self):
        try:
            self.clear()
            self.ser.close()
        except Exception:
            pass
