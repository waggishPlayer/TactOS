// ============================================================
//  Tacura — Arduino Braille Cell Controller  (FIXED)
//  Protocol (from Pi over Serial @ 9600):
//    "A\n"      → display the Braille pattern for letter A and HOLD it
//    "CLEAR\n"  → lower all dots
//    "TEST\n"   → cycle all dots up then down (startup self-test)
//  Protocol (Arduino → Pi):
//    "READY\n"  → sent once on boot
//    "BUTTON\n" → sent on each debounced button press
// ============================================================

#include <Servo.h>

Servo dot1;  // Pin 9  → Braille dot 1 (top-left)
Servo dot2;  // Pin 10 → Braille dot 2 (middle-left)
Servo dot3;  // Pin 11 → Braille dot 3 (bottom-left)
Servo dot4;  // Pin 6  → Braille dot 4 (top-right)
Servo dot5;  // Pin 5  → Braille dot 5 (middle-right)
Servo dot6;  // Pin 3  → Braille dot 6 (bottom-right)

const int DOT_UP   = 90;
const int DOT_DOWN = 0;

// ── Button ──────────────────────────────────────────────────
const int BUTTON_PIN       = 12;
bool      lastButtonState  = HIGH;
unsigned long lastDebounce = 0;
const unsigned long DEBOUNCE_MS = 250;

// ── Braille lookup (a-z, index 0-25) ────────────────────────
// Each row: {dot1, dot2, dot3, dot4, dot5, dot6}
const int BRAILLE[26][6] = {
  {1,0,0,0,0,0}, // a
  {1,1,0,0,0,0}, // b
  {1,0,0,1,0,0}, // c
  {1,0,0,1,1,0}, // d
  {1,0,0,0,1,0}, // e
  {1,1,0,1,0,0}, // f
  {1,1,0,1,1,0}, // g
  {1,1,0,0,1,0}, // h
  {0,1,0,1,0,0}, // i
  {0,1,0,1,1,0}, // j
  {1,0,1,0,0,0}, // k
  {1,1,1,0,0,0}, // l
  {1,0,1,1,0,0}, // m
  {1,0,1,1,1,0}, // n
  {1,0,1,0,1,0}, // o
  {1,1,1,1,0,0}, // p
  {1,1,1,1,1,0}, // q
  {1,1,1,0,1,0}, // r
  {0,1,1,1,0,0}, // s
  {0,1,1,1,1,0}, // t
  {1,0,1,0,0,1}, // u
  {1,1,1,0,0,1}, // v
  {0,1,0,1,1,1}, // w
  {1,0,1,1,0,1}, // x
  {1,0,1,1,1,1}, // y
  {1,0,1,0,1,1}  // z
};

// ── Helpers ──────────────────────────────────────────────────

void setPattern(const int p[6]) {
  dot1.write(p[0] ? DOT_UP : DOT_DOWN);
  dot2.write(p[1] ? DOT_UP : DOT_DOWN);
  dot3.write(p[2] ? DOT_UP : DOT_DOWN);
  dot4.write(p[3] ? DOT_UP : DOT_DOWN);
  dot5.write(p[4] ? DOT_UP : DOT_DOWN);
  dot6.write(p[5] ? DOT_UP : DOT_DOWN);
}

void allDown() {
  dot1.write(DOT_DOWN);
  dot2.write(DOT_DOWN);
  dot3.write(DOT_DOWN);
  dot4.write(DOT_DOWN);
  dot5.write(DOT_DOWN);
  dot6.write(DOT_DOWN);
}

void allUp() {
  dot1.write(DOT_UP);
  dot2.write(DOT_UP);
  dot3.write(DOT_UP);
  dot4.write(DOT_UP);
  dot5.write(DOT_UP);
  dot6.write(DOT_UP);
}

void selfTest() {
  // Raise all dots, hold, lower all — confirms all servos work
  allUp();
  delay(600);
  allDown();
  delay(300);
}

// ── Setup ────────────────────────────────────────────────────

void setup() {
  dot1.attach(9,  500, 2500);
  dot2.attach(10, 500, 2500);
  dot3.attach(11, 500, 2500);
  dot4.attach(6,  500, 2500);
  dot5.attach(5,  500, 2500);
  dot6.attach(3,  500, 2500);

  pinMode(BUTTON_PIN, INPUT_PULLUP);
  Serial.begin(9600);

  allDown();
  delay(500);
  selfTest();

  Serial.println("READY");
}

// ── Loop ─────────────────────────────────────────────────────

void loop() {

  // ── 1. Button check ──────────────────────────────────────
  bool reading = digitalRead(BUTTON_PIN);
  if (reading == LOW && lastButtonState == HIGH) {
    unsigned long now = millis();
    if (now - lastDebounce > DEBOUNCE_MS) {
      lastDebounce = now;
      Serial.println("BUTTON");   // <-- ONLY line sent; no debug spam
    }
  }
  lastButtonState = reading;

  // ── 2. Serial command handler ─────────────────────────────
  if (Serial.available() > 0) {
    String cmd = Serial.readStringUntil('\n');
    cmd.trim();
    if (cmd.length() == 0) return;

    // --- CLEAR: lower all dots ---
    if (cmd == "CLEAR") {
      allDown();
      return;
    }

    // --- TEST: run self-test ---
    if (cmd == "TEST") {
      selfTest();
      return;
    }

    // --- Single letter A-Z (or a-z): display and HOLD ---
    // The pattern stays raised until the next command.
    // No auto-clear after a timer. This is the key fix.
    if (cmd.length() == 1) {
      char ch = cmd[0];
      if (ch >= 'A' && ch <= 'Z') ch += 32;  // normalise to lowercase

      if (ch >= 'a' && ch <= 'z') {
        int idx = ch - 'a';
        setPattern(BRAILLE[idx]);
        // Pattern is now held. Do NOT call allDown() here.
        return;
      }
    }

    // --- 6-bit raw pattern (e.g. "100100") ---
    // Allows Pi to display any arbitrary dot combination.
    if (cmd.length() == 6) {
      bool valid = true;
      for (int i = 0; i < 6; i++) {
        if (cmd[i] != '0' && cmd[i] != '1') { valid = false; break; }
      }
      if (valid) {
        int p[6];
        for (int i = 0; i < 6; i++) p[i] = (cmd[i] == '1') ? 1 : 0;
        setPattern(p);
        return;
      }
    }
  }
}
