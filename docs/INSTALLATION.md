# Windows 11 Installation

These instructions assume a fresh Windows 11 setup and the project root
checked out locally. Connect the ESP32 and UNO R4 with USB data cables; do not
connect the peripheral wiring until you have reviewed the
[hardware guide](HARDWARE.md).

## 1. Install Python and project dependencies

Install Python 3.13 for Windows from [python.org](https://www.python.org/downloads/windows/).
During setup, enable the option to add Python to `PATH`. Open PowerShell in
the project root and verify the interpreter:

```powershell
py -3.13 --version
```

Create and activate a project virtual environment, then install the packages
listed in `requirements.txt`:

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

If PowerShell blocks activation, follow Microsoft's guidance for script
execution policy or activate the environment from a Command Prompt instead.
Do not run downloaded scripts from untrusted sources to change the policy.

## 2. Install Ollama and create NOVA's model

Install Ollama for Windows from [ollama.com](https://ollama.com/download/windows).
Open a new terminal after installation, then download the base model and
create the model name used by NOVA:

```powershell
ollama pull phi3:mini
ollama create nova-phi3 -f .\Modelfile
ollama list
```

The root `Modelfile` is based on `phi3:mini`. NOVA sends requests to Ollama at
`http://localhost:11434`; keep Ollama available while using NOVA.

## 3. Download the Vosk English speech model

Download and extract the small US English model
[`vosk-model-small-en-us-0.15`](https://alphacephei.com/vosk/models). The
backend's current `VOSK_MODEL_PATH` expects the model directory at:

```text
python\vosk-model-small-en-us-0.15\vosk-model-small-en-us-0.15\
```

Create the outer `python\vosk-model-small-en-us-0.15` directory, then put the
extracted `vosk-model-small-en-us-0.15` directory inside it. The model files
should therefore be beneath the nested path shown above. Keep downloaded
model files local; they are not part of the source release. Voice capture
also requires an available Windows input device whose name contains
`Microphone Array`, as that is the device name the current backend searches
for.

## 4. Configure the serial ports

Find the COM port assigned to each board in Windows Device Manager under
**Ports (COM & LPT)**. The application defaults to ESP32 `COM9` and UNO R4
`COM10`; those numbers may differ on your computer.

For a PowerShell session, set the variables before launching NOVA:

```powershell
$env:NOVA_ESP32_PORT = "COM9"
$env:NOVA_UNO_PORT = "COM10"
```

Replace the example port values with the values shown on your computer. These
session variables are inherited by the launcher. `.env.example` documents
the defaults but is not automatically loaded by the application.

## 5. Build and upload the firmware

Install Visual Studio Code and its **PlatformIO IDE** extension, then open
the project root as a PlatformIO project. PlatformIO uses the environments in
`platformio.ini`:

- `esp32doit-devkit-v1` for the ESP32 DOIT DevKit V1.
- `uno_r4_minima` for the Arduino UNO R4 Minima.

Alternatively, with the project virtual environment active, install the
PlatformIO CLI and upload each board from the project root:

```powershell
python -m pip install platformio
pio run -e esp32doit-devkit-v1 -t upload
pio run -e uno_r4_minima -t upload
```

Upload to one board at a time and select the correct upload port if prompted.
PlatformIO downloads the board platforms and libraries declared in
`platformio.ini`. Close any serial monitor that has the board's port open
before upload or before starting NOVA.

## 6. Wire and launch NOVA

With power disconnected, wire the LCD, button, RGB LED, ultrasonic sensor,
and servo as described in [HARDWARE.md](HARDWARE.md). Recheck the voltage and
external servo-power requirements before connecting USB or the 5V supply.

In the same PowerShell session where you set the COM-port variables, from the
project root run:

```powershell
.\launch_nova.bat
```

The launcher starts the backend with the local API and opens the UI in
Microsoft Edge or Google Chrome. The UI is available at
`http://127.0.0.1:8000/`; the status endpoint is
`http://127.0.0.1:8000/api/status`.

## Troubleshooting

- **Port is already in use:** Close Arduino IDE Serial Monitor, PlatformIO
  Monitor, and any other program connected to either board. NOVA needs to open
  both serial ports itself.
- **Wrong board or COM port:** Recheck Device Manager and set
  `NOVA_ESP32_PORT` and `NOVA_UNO_PORT` in the same shell used to run the
  launcher.
- **No voice input:** Verify the microphone is available and its device name
  contains `Microphone Array`. Confirm the Vosk model files are at the path
  listed above.
- **No AI response:** Confirm Ollama is running and `ollama list` includes
  `nova-phi3`.
- **Backend does not start:** Confirm Python dependencies are installed and
  port 8000 is available. The launcher writes runtime diagnostics under
  `logs\`; those logs are local troubleshooting output, not release files.
- **Hardware does not respond:** Check firmware upload environment, wiring,
  common ground for the external servo supply, and the safety notes in
  [HARDWARE.md](HARDWARE.md).
