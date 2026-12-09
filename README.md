<div align="center">

<img src="https://raw.githubusercontent.com/metadore/project_nova-/main/ui.png" width="850" alt="NOVA MINI AI Dashboard">

# 💜 NOVA MINI//AI 🌸

### Your little local AI companion, connected to the physical world.

*A laptop-hosted AI assistant powered by Python, Ollama, ESP32 and Arduino.*

<br>

![Python](https://img.shields.io/badge/Python-3.13-9B7EDE?style=for-the-badge&logo=python&logoColor=white)
![Ollama](https://img.shields.io/badge/Ollama-Local_AI-DB91C8?style=for-the-badge)
![ESP32](https://img.shields.io/badge/ESP32-Hardware-C9A0DC?style=for-the-badge)
![Arduino](https://img.shields.io/badge/Arduino-UNO_R4-E8A6C8?style=for-the-badge&logo=arduino&logoColor=white)
![License](https://img.shields.io/badge/License-MIT-DDA0DD?style=for-the-badge)

<br>

**Local AI ♡ Voice Interaction ♡ Hardware Integration ♡ Persistent Memory**

</div>

---

## 🎀 About NOVA

NOVA MINI//AI is an experimental, laptop-hosted AI assistant connected to an ESP32 and an Arduino UNO R4.

The Python application runs locally on Windows, handles voice and chat requests, and communicates with both microcontrollers over USB serial.

NOVA combines local AI inference, speech recognition, text-to-speech, a web dashboard, and physical hardware interaction into one experimental assistant.

> ♡ Built to explore the connection between artificial intelligence and the physical world.

---

## ✨ Features

| Feature | Description |
|:---|:---|
| 🎤 Voice Input | Local speech recognition using Vosk. |
| 🧠 Local AI | Ollama-powered responses using the `nova-phi3` model. |
| 🔊 Text-to-Speech | Spoken responses using `pyttsx3` and Windows voices. |
| 🖥️ Web Dashboard | Local interface for chat, voice, status and memories. |
| 💡 RGB Status | ESP32 RGB LED indicates assistant states. |
| 📟 LCD Display | I2C LCD displays NOVA's hardware status. |
| 🔘 Physical Interaction | ESP32 button can initiate a voice session. |
| 📡 Distance Sensing | UNO R4 receives ultrasonic sensor telemetry. |
| ⚙️ Servo Control | Control an SG90-compatible servo through the backend. |
| 💾 Persistent Memory | Locally stored memories in `python/memory.json`. |

### 🏡 Local-first architecture

- Speech recognition runs locally after downloading the Vosk model.
- Ollama performs inference locally after installing the model.
- Hardware communication uses USB serial.
- The web interface is hosted on localhost.

Initial setup requires downloading software dependencies and AI model files.

---

## 🖥️ Dashboard Preview

<div align="center">

<img src="https://raw.githubusercontent.com/metadore/project_nova-/main/ui.png" width="850" alt="NOVA Dashboard Preview">

*The NOVA MINI//AI local assistant interface.*

</div>

---

## 🔌 Hardware Setup

<div align="center">

<img src="https://raw.githubusercontent.com/metadore/project_nova-/main/hardware_setup1.jpg" width="750" alt="NOVA Hardware Setup">

*Physical hardware setup and microcontroller connections.*

</div>

### 💜 ESP32 — LCD, Button and RGB LED

| Component | ESP32 Pin |
|:---|:---:|
| LCD SDA | GPIO 21 |
| LCD SCL | GPIO 22 |
| Button | GPIO 18 |
| RGB LED Red | GPIO 25 |
| RGB LED Green | GPIO 26 |
| RGB LED Blue | GPIO 27 |

**Additional wiring:**

- LCD VCC → 5V, GND → GND.
- Button connects between GPIO 18 and GND.
- RGB LED common GND → ESP32 GND.

### 🌸 Arduino UNO R4 Minima — Sensors and Servo

| Component | UNO R4 Pin |
|:---|:---:|
| HC-SR04 TRIG | D5 |
| HC-SR04 ECHO | D6 |
| SG90 Servo Signal | D9 |

**Additional wiring:**

- HC-SR04 VCC → 5V and GND → GND.
- SG90 signal → D9.
- SG90 power → external regulated 5V supply.
- Connect external supply GND to UNO GND.
- Do not connect the external servo supply's positive terminal to the UNO 5V pin.

### ⚠️ Hardware Safety

- ESP32 and UNO R4 are separate controllers.
- ESP32 GPIO pins use 3.3V logic and are not 5V tolerant.
- Verify component voltage requirements before connecting.
- Ensure LCD I2C pull-ups are safe for the ESP32.
- Use an appropriate external supply for the servo.

📖 See the [complete hardware wiring and safety guide](docs/HARDWARE.md) before connecting components.

---

## 🧩 System Architecture

NOVA uses a Python backend as the central communication layer between the browser, local AI models, audio devices and both microcontrollers.

```mermaid
flowchart LR
    Browser["🌸 Browser UI"] <-->|"HTTP / WebSocket"| Backend["Python Backend<br/>FastAPI + Serial Bridge"]

    Microphone["Microphone"] -->|Audio| Backend
    Backend -->|Local Recognition| Vosk["Vosk Model"]

    Backend <-->|"Local HTTP API"| Ollama["Ollama<br/>nova-phi3"]

    Backend -->|Speech| TTS["pyttsx3 / Windows Voice"]
    TTS --> Speaker["Speaker"]

    Backend <-->|"USB Serial"| ESP32["ESP32 Firmware"]

    ESP32 --> LCD["I2C LCD"]
    ESP32 --> RGB["RGB LED"]
    Button["Physical Button"] --> ESP32
    ESP32 -->|"Button Events"| Backend

    Backend <-->|"USB Serial"| UNO["Arduino UNO R4"]

    UNO <-->|"Distance Telemetry"| Sensor["Ultrasonic Sensor"]
    UNO -->|Servo Commands| Servo["SG90 Servo"]
```

### 🔧 Communication

| Connection | Protocol | Baud Rate |
|:---|:---|:---:|
| Browser ↔ Backend | HTTP / WebSocket | — |
| Backend ↔ ESP32 | USB Serial | 115200 |
| Backend ↔ UNO R4 | USB Serial | 115200 |
| Backend ↔ Ollama | Local HTTP API | — |

---

## 🛠️ Hardware Requirements

- Windows laptop or PC with microphone and speakers.
- ESP32 DOIT DevKit V1.
- Arduino UNO R4 Minima.
- 16×2 I2C LCD (firmware expects address `0x27`).
- Momentary push button.
- RGB LED with current-limiting resistors.
- HC-SR04 ultrasonic sensor.
- SG90-compatible servo.
- Separate regulated 5V servo power supply.
- USB data cables for both boards.

---

## 💻 Software Requirements

| Software | Requirement |
|:---|:---|
| Operating System | Windows 11 |
| Python | 3.13 |
| Local AI Runtime | Ollama for Windows |
| AI Model | `nova-phi3` |
| Speech Recognition | Vosk |
| Backend | FastAPI |
| Hardware Framework | PlatformIO |
| Browser | Microsoft Edge / Google Chrome |
| Speech Output | pyttsx3 |

---

## 🚀 Installation & Startup

Follow the detailed [Windows Installation Guide](docs/INSTALLATION.md).

### 1. Clone the repository

```powershell
git clone https://github.com/metadore/project_nova-.git

cd project_nova-
```

### 2. Install dependencies

Follow the Python dependency installation instructions in the installation guide.

### 3. Install Ollama

Install Ollama for Windows and create NOVA's local model using the root `Modelfile`.

### 4. Download the Vosk model

Download the small English Vosk model and place it at the path specified in the installation guide.

### 5. Configure hardware

Connect both boards through USB.

Default serial port configuration:

```env
NOVA_ESP32_PORT=COM9
NOVA_UNO_PORT=COM10
```

Change these values to match the COM ports assigned to your own boards.

The root `.env.example` records the default values. The application does not automatically load `.env` files.

### 6. Upload firmware

Open the project in VS Code with PlatformIO and upload the appropriate firmware environments for:

- ESP32 DOIT DevKit V1.
- Arduino UNO R4 Minima.

### 7. Launch NOVA 🌸

From the project root:

```powershell
.\launch_nova.bat
```

The launcher starts the backend if it is not already running and opens the dashboard in an Edge or Chrome app-style window.

**Local dashboard:**

```text
http://127.0.0.1:8000/
```

---

## 🧪 Experimental Features & Limitations

NOVA is an experimental hobby project and has not been validated across every PC, microcontroller or peripheral combination.

Current hardware and software dependencies include:

- Voice input currently searches for an input device whose name contains `Microphone Array`.
- Voice input requires the Vosk model at the configured installation path.
- LCD, button and RGB LED operation depend on correct wiring and matching firmware.
- Distance sensing and servo control require the UNO R4 and connected peripherals.
- Serial ports are typically exclusive. Close serial monitors and other applications using either board before launching NOVA.

Hardware-dependent features may require configuration changes for different environments.

---

## 📁 Project Structure

```text
project_nova-/
│
├── assets/
│
├── docs/
│   ├── HARDWARE.md
│   └── INSTALLATION.md
│
├── firmware/
│   ├── ESP32/
│   └── UNO_R4/
│
├── python/
│   ├── serial_bridge.py
│   ├── memory.json
│   └── ...
│
├── ui/
│
├── launch_nova.bat
├── launch_nova.ps1
├── Modelfile
├── requirements.txt
├── .env.example
├── .gitignore
├── LICENSE
└── README.md
```

*Directory names are illustrative; refer to the repository for the current implementation.*

---

## 💗 Future Possibilities

NOVA is an ongoing hardware and AI experiment.

Potential directions include:

- More advanced local AI models.
- Improved conversational memory.
- Additional sensor integrations.
- Expanded hardware state synchronization.
- More interactive dashboard animations.
- Improved voice interaction and feedback.

---

## 📜 License

NOVA MINI//AI is released under the **MIT License**.

Copyright © 2026 Arcos.

See [LICENSE](LICENSE) for details.

---

<div align="center">

### 💜 Made with curiosity, code and a little bit of magic 🌸

**NOVA MINI//AI**

*Small hardware. Local intelligence. Endless possibilities.*

<br>

![Made with Love](https://img.shields.io/badge/Made_with-♡-E8A6C8?style=flat-square)
![Built Locally](https://img.shields.io/badge/AI-Running_Locally-BB9DDC?style=flat-square)

</div>
