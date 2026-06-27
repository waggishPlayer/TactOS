# Tacura Arduino Firmware

This folder contains the Arduino C++ firmware (`tacura_arduino.ino`) driving the 6-dot haptic Braille display cell.

## Features
* **Microsecond-accurate Servo Control**: Drives 6 sub-micro servos using hardware PWM on pins 3, 5, 6, 9, 10, and 11.
* **Serial Protocol Handler**: Parses incoming commands over USB Serial (9600 baud).
* **State Retention**: Once a character is set, the pattern stays raised until explicitly cleared or updated.
* **Boot Self-Test**: Automatically cycles all dots up and down on boot to verify physical movement.

## Uploading Firmware
Use the Arduino IDE or `arduino-cli`:

```bash
arduino-cli compile --fqbn arduino:avr:uno tacura_arduino.ino
arduino-cli upload -p /dev/ttyACM0 --fqbn arduino:avr:uno tacura_arduino.ino
```
