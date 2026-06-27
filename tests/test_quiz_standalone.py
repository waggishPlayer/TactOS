import time
from keyboard import TacuraKeyboard, Key
from quiz import QuizSession

def speak(msg):
    print(f"[SPEAK] {msg}")

def show(x):
    print(f"[DISPLAY] {x}")

def clear():
    print("[CLEAR]")

profile = {"quiz_level": 1, "quiz_score": 0, "quiz_best_streak": 0}
keyboard = TacuraKeyboard()
q = QuizSession(profile, speak, show, clear)

print("Starting Standalone Quiz Test. Press keys on your Pi keyboard. Press MODE to exit.")
q.start()

try:
    while True:
        ev = keyboard.get(timeout=0.1)
        if not ev:
            continue
        
        if ev.kind == Key.CHAR:
            print(f"[INPUT] Character parsed: {ev.data}")
            res = q.handle_chord(ev.data)
            print(f"  -> Score: {res['score']}, Streak: {res['streak']}, Correct: {res['correct']}")
        elif ev.kind == Key.MODE:
            print("Exiting standalone quiz test.")
            break
        elif ev.kind == Key.ENTER:
            print(q.status())
            
except KeyboardInterrupt:
    pass
finally:
    keyboard.stop()
