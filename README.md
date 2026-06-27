# ⠞⠁⠉⠥⠗⠁ Tacura: Low-Cost Audio-Tactile Braille Assistive Device

> **An affordable, multimodal literacy, note-taking, and AI web-browsing assistive ecosystem for visually impaired learners powered by Raspberry Pi, Arduino, and Neural AI.**

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11+-blue.svg)](https://www.python.org/)
[![Hardware: RPi + Arduino](https://img.shields.io/badge/Hardware-Raspberry%20Pi%20%7C%20Arduino-red.svg)](#hardware-architecture)
[![TTS: Piper Neural](https://img.shields.io/badge/TTS-Piper%20Neural-green.svg)](https://github.com/rhasspy/piper)
[![AI: Groq LLM](https://img.shields.io/badge/AI-Groq%20Llama%203.1-orange.svg)](https://groq.com/)

---

## 💡 Overview

**Tacura** is an innovative, low-cost assistive technology platform designed to bridge the accessibility gap for visually impaired students. Combining physical haptic feedback with real-time neural speech synthesis and generative AI, Tacura serves as an interactive Braille tutor, a digital notebook, and a voice-guided web search engine.

Traditional dynamic Braille displays cost thousands of dollars. Tacura delivers a functional **servo-actuated 6-dot physical Braille cell** paired with a **10-key GPIO chord keyboard** for under $50 in hardware components.

---

## 🌟 Key Features & Operating Modes

Tacura features a modular state machine cycled using the dedicated **Mode** key:

| Mode | Icon | Description |
|---|---|---|
| **LEARN** | 📖 | **Guided Braille Literacy**: Step-by-step alphabet exploration. Displays letters on the haptic cell with synchronised neural TTS speech. |
| **QUIZ** | 🎮 | **Gamified Typing Practice**: Interactive quizzes testing chord memory with score tracking, levels, streak bonuses, and AI audio feedback. |
| **NOTES** | 📝 | **Tactile Notebook**: Compose and edit notes using the 6-dot Braille chord keyboard. Auto-saves locally with audio playback. |
| **WEB** | 🌐 | **AI-Powered Web Search**: Type queries using Braille chords. Leverages Groq (Llama 3.1) & Wikipedia REST API to synthesize concise, screen-reader-friendly summaries. |
| **READ** | 🔊 | **Note Review**: Browse and read back stored notes letter-by-letter on the physical display or via high-quality audio. |

---

## 🏗️ System Architecture

```
                    +-----------------------------------+
                    |   10-Key GPIO Chord Keyboard     |
                    |  (6 Dot Keys + Space/Enter/Back/Mode)
                    +-----------------+-----------------+
                                      | GPIO (Active-LOW)
                                      v
+-----------------------------------------------------------------------+
|                         RASPBERRY PI HOST                             |
|                                                                       |
|   +------------------+     +------------------+     +-------------+   |
|   |  TacuraKeyboard  | --> |  State Machine   | --> | Piper TTS   |   |
|   |  (GPIO Debouncer)|     |  (main.py)       |     | (Neural Audio)
|   +------------------+     +--------+---------+     +-------------+   |
|                                     |                                 |
|                                     v                                 |
|                            +------------------+                       |
|                            |   Web Agent &    |                       |
|                            |   Groq AI Engine |                       |
|                            +------------------+                       |
|                                     | Serial (USB / 9600 Baud)        |
+-------------------------------------|---------------------------------+
                                      v
                    +-----------------------------------+
                    |         ARDUINO CONTROLLER        |
                    | (Drives 6 Sub-Micro Servos for    |
                    |  Dynamic Haptic Braille Feedback) |
                    +-----------------------------------+
```

---

## 🛠️ Repository Structure

```text
Tacura/
├── README.md                           # Project showcase & documentation
├── requirements.txt                    # Python package dependencies
├── start_tacura.sh                     # System startup & environment launcher
├── firmware/                           # Micro-controller C++ codebase
│   ├── tacura_arduino.ino             # Arduino Uno Servo driver & serial protocol handler
│   └── README.md                       # Firmware compiling & flashing instructions
├── src/                                # Core Python software modules
│   ├── main.py                         # Application entry point, event loop & state machine
│   ├── keyboard.py                     # GPIO debouncer & 6-dot chord release trigger logic
│   ├── arduino_bridge.py               # Serial interface to the physical Braille cell
│   ├── braille_map.py                  # Standard English Braille dot-matrix lookup table
│   ├── speech.py                       # Speech-to-text / Audio processing module
│   ├── tts.py                          # Offline Piper neural text-to-speech wrapper
│   ├── quiz.py                         # Gamified typing session manager
│   ├── notes.py                        # Accessible text buffer & note persistence module
│   ├── web_agent.py                    # Intelligent Web search summaries (Groq + Wikipedia)
│   ├── groq_client.py                  # AI feedback tutor client
│   ├── state.py                        # Learner profile & progression storage manager
│   └── sync.py                         # Session telemetry and cloud analytics sync
├── data/                               # Saved student profiles and note archives
│   └── learner_profile.json            # Profile schema
└── docs/                               # Schematics and hardware blueprints
    └── hardware_spec.md                # Complete wiring diagrams and GPIO pin maps
```

---

## 🔌 Hardware Setup & Pinout Summary

### 1. Raspberry Pi GPIO Pin Map
* **Dot Keys (1-6)**: `GPIO 5`, `GPIO 6`, `GPIO 13`, `GPIO 19`, `GPIO 26`, `GPIO 21`
* **Control Keys**: `Space` (`GPIO 20`), `Enter` (`GPIO 16`), `Back` (`GPIO 12`), `Mode` (`GPIO 25`)

### 2. Arduino Servo Control Pins
* **Dot Servos (1-6)**: Pins `9`, `10`, `11` (Left column) and Pins `6`, `5`, `3` (Right column)

*For complete wiring diagrams and voltage specifications, refer to [docs/hardware_spec.md](docs/hardware_spec.md).*

---

## 🚀 Quick Start Guide

### 1. Prerequisites
Ensure you are running Raspberry Pi OS (Linux) with Python 3.11+ installed.

### 2. Installation
Clone the repository and install dependencies:

```bash
git clone https://github.com/your-username/Tacura.git
cd Tacura
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

### 3. Flash Arduino Firmware
Compile and upload `firmware/tacura_arduino.ino` to your connected Arduino Uno via USB.

### 4. Running Tacura
Set your Groq API key (optional, for web searching and AI tutoring) and start the system:

```bash
export GROQ_API_KEY="your-api-key-here"
./start_tacura.sh
```

---

## 📄 License
This project is open-source and available under the [MIT License](LICENSE).
