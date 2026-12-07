# NOVA MINI AI

NOVA MINI//AI is an experimental, laptop-hosted AI assistant project connected
to an ESP32 and an Arduino UNO R4. The Python application runs locally on
Windows, handles voice and chat requests, and communicates with both boards
over USB serial.

## Features

- Voice input with local Vosk speech recognition.
- Ollama-powered responses using the locally hosted `nova-phi3` model.
- Text-to-speech through `pyttsx3` and an available Windows speech voice.
- ESP32 status display on an I2C LCD and RGB LED state indications.
- Physical ESP32 button that can start a voice session when the backend is
  running and available.
- UNO R4 ultrasonic distance telemetry and servo-angle commands.
- Local web UI for chat, voice requests, connection status, and saved memories.

Speech recognition runs locally after the Vosk model has been downloaded.
Ollama also runs locally once its model has been installed. Initial setup
requires downloading software and model files.

## Hardware Connections

### ESP32 — LCD, Button and RGB LED

| Component | ESP32 Pin |
| --- | --- |
| LCD SDA | GPIO 21 |
| LCD SCL | GPIO 22 |
| Button | GPIO 18 |
| RGB LED Red | GPIO 25 |
| RGB LED Green | GPIO 26 |
| RGB LED Blue | GPIO 27 |

Additional wiring:

- LCD VCC → 5V, GND → GND.
- Button connects between GPIO 18 and GND.
- RGB LED common GND → ESP32 GND.

### Arduino UNO R4 Minima — Sensors and Servo

| Component | UNO R4 Pin |
| --- | --- |
| HC-SR04 TRIG | D5 |
| HC-SR04 ECHO | D6 |
| SG90 Servo Signal | D9 |

Additional wiring:

- HC-SR04 VCC → 5V and GND → GND.
- SG90 signal → D9.
- SG90 power → external regulated 5V supply.
- Connect external supply GND to UNO GND.
- Do not connect the external servo supply's positive terminal to the UNO 5V pin.

### Important

- The ESP32 and UNO R4 are separate controllers.
- The ESP32 uses 3.3V GPIO logic; its GPIO pins are not 5V tolerant.
- Verify component voltage requirements before connecting. In particular,
  ensure the LCD's I2C pull-ups are safe for the ESP32.
- See the [complete hardware wiring and safety guide](docs/HARDWARE.md) for
  details.

## Architecture

```mermaid
flowchart LR
    Browser["Browser UI"] <-->|"HTTP / WebSocket on localhost:8000"| Backend["Python backend<br/>FastAPI and serial_bridge"]
    Microphone -->|audio| Backend
    Backend -->|local recognition| Vosk["Vosk model"]
    Backend <-->|"local HTTP API"| Ollama["Ollama<br/>nova-phi3"]
    Backend -->|speech| TTS["pyttsx3 / Windows voice"]
    TTS --> Speaker
    Backend <-->|"USB serial, 115200 baud"| ESP32["ESP32 firmware"]
    ESP32 --> LCD["I2C LCD"]
    ESP32 --> RGB["RGB LED"]
    Button["Physical button"] --> ESP32
    ESP32 -->|"button event over serial"| Backend
    Backend <-->|"USB serial, 115200 baud"| UNO["UNO R4 firmware"]
    UNO <-->|"distance telemetry"| Sensor["Ultrasonic sensor"]
    UNO -->|servo commands| Servo["SG90 servo"]
```

## Hardware

- Windows laptop or PC with a microphone and speakers.
- ESP32 DOIT DevKit V1.
- Arduino UNO R4 Minima.
- 16x2 I2C LCD (firmware expects I2C address `0x27`).
- Momentary button and RGB LED with current-limiting resistors.
- Ultrasonic sensor with TRIG/ECHO pins.
- SG90-compatible servo and a separate regulated 5V supply.
- USB data cables for both boards.

See the [hardware and wiring guide](docs/HARDWARE.md) before connecting
components. Review its voltage and power safety notes before powering the
boards.

## Software requirements

- Windows 11.
- Python 3.13.
- Ollama for Windows.
- Visual Studio Code with the PlatformIO IDE extension, or the PlatformIO CLI.
- Microsoft Edge or Google Chrome for the launcher's app-style UI window.

## Installation and startup

Follow the step-by-step [Windows installation guide](docs/INSTALLATION.md).
In brief, you will install the Python dependencies, install Ollama and create
NOVA's model from the root `Modelfile`, download the Vosk small English model,
configure both serial ports, and upload the two PlatformIO firmware
environments.

The serial port defaults are `NOVA_ESP32_PORT=COM9` and
`NOVA_UNO_PORT=COM10`. Set these environment variables to the COM ports
assigned to your own boards. The root `.env.example` records the default
values; the application does not load `.env` files automatically.

After setup, start NOVA from the project root:

```powershell
.\launch_nova.bat
```

The launcher starts the backend if it is not already running and opens the UI
in Edge or Chrome. The local UI is served at `http://127.0.0.1:8000/`.

## Experimental and hardware-dependent features

NOVA is a hobby prototype and has not been validated across all PC, board, or
peripheral combinations. Voice input currently looks for an input device whose
name contains `Microphone Array`; a different device name can prevent voice
capture from initializing. Voice input also requires the Vosk model at the
path described in the installation guide.

LCD, button, RGB LED, distance sensing, and servo operation require correctly
wired hardware, compatible boards, available serial ports, and the matching
firmware. Serial ports are typically exclusive: close serial monitors and
other applications using either board before launching NOVA.

## License

NOVA MINI//AI is released under the [MIT License](LICENSE), copyright
© 2026 Arcos.
