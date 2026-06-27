# Tacura Hardware Architecture & Pinout Guide

## System Overview
Tacura is a hybrid embedded system consisting of a **Raspberry Pi** (host computer running Linux, neural TTS, ASR, and AI web agents) connected to an **Arduino** (dedicated real-time micro-controller managing servo-driven haptic Braille cells).

---

## Pinout Mapping

### 1. Raspberry Pi GPIO (Chord Keyboard & Navigation)
All switches are wired active-LOW using internal pull-up resistors (`GPIO.PUD_UP`).

| Component | Function | Raspberry Pi GPIO Pin | Physical Header Pin | Active Logic |
|---|---|---|---|---|
| **Dot 1** | Top-Left Braille key | `GPIO 5` | Pin 29 | LOW when pressed |
| **Dot 2** | Middle-Left Braille key | `GPIO 6` | Pin 31 | LOW when pressed |
| **Dot 3** | Bottom-Left Braille key | `GPIO 13` | Pin 33 | LOW when pressed |
| **Dot 4** | Top-Right Braille key | `GPIO 19` | Pin 35 | LOW when pressed |
| **Dot 5** | Middle-Right Braille key | `GPIO 26` | Pin 37 | LOW when pressed |
| **Dot 6** | Bottom-Right Braille key | `GPIO 21` | Pin 40 | LOW when pressed |
| **Space** | Spacebar / Repeat Audio | `GPIO 20` | Pin 38 | LOW when pressed |
| **Enter** | Confirm / Advance | `GPIO 16` | Pin 36 | LOW when pressed |
| **Back** | Delete / Previous | `GPIO 12` | Pin 32 | LOW when pressed |
| **Mode** | Mode Switcher / Shortcut | `GPIO 25` | Pin 22 | LOW when pressed |

---

### 2. Arduino Servo Control (6-Dot Haptic Braille Cell)
Servos raise pins to represent active Braille dots. Controlled via PWM signals.

| Braille Dot | Position | Arduino PWM Pin | Pulse Width Range | Angles (Up / Down) |
|---|---|---|---|---|
| **Dot 1** | Top-Left | `Pin 9` | 500us – 2500us | 90° (Up) / 0° (Down) |
| **Dot 2** | Middle-Left | `Pin 10` | 500us – 2500us | 90° (Up) / 0° (Down) |
| **Dot 3** | Bottom-Left | `Pin 11` | 500us – 2500us | 90° (Up) / 0° (Down) |
| **Dot 4** | Top-Right | `Pin 6` | 500us – 2500us | 90° (Up) / 0° (Down) |
| **Dot 5** | Middle-Right | `Pin 5` | 500us – 2500us | 90° (Up) / 0° (Down) |
| **Dot 6** | Bottom-Right | `Pin 3` | 500us – 2500us | 90° (Up) / 0° (Down) |
| **Button**| Hardware Trigger | `Pin 12` | Input Pull-Up | LOW when pressed |

---

## Serial Communication Protocol
The Raspberry Pi communicates with the Arduino over USB Serial at **9600 Baud**.

* **`A`..`Z`**: Sets the corresponding 6-dot Braille letter pattern and holds it indefinitely.
* **`CLEAR`**: Lowers all 6 servo dots.
* **`TEST`**: Runs a hardware self-test (raises all dots sequentially, then lowers).
* **`100100`**: Raw 6-bit string setting custom dot combinations (bit 0 = dot 1).
