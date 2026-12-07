
import serial
import time
import threading
import json
import re
import urllib.request
import urllib.error
import os
import pyttsx3
import sounddevice as sd
import numpy as np
import sys
from datetime import datetime, timezone

from vosk import Model, KaldiRecognizer
from pathlib import Path
from memory_manager import MemoryManager
from uno_controller import UnoController
from voice_capture import get_capture_settings, mono_audio
from button_events import queue_button_event_if_idle
from tts_worker import SerializedTTS
from esp32_protocol import (
    ESP32SerialWriter,
    animation_command_for_state,
    audio_level_command,
)
from speech_visualizer import SpeechProgressVisualizer

# ==========================================
# CONFIGURATION
# ==========================================

PORT = os.environ.get("NOVA_ESP32_PORT", "COM9")
BAUD_RATE = 115200

MODEL = "nova-phi3"
OLLAMA_URL = "http://localhost:11434/api/chat"

MIC_NAME = "Microphone Array"

VOSK_MODEL_PATH = (
    Path(__file__).resolve().parent
    / "vosk-model-small-en-us-0.15"
    / "vosk-model-small-en-us-0.15"
)

MEMORY_FILE = Path(__file__).resolve().parent / "memory.json"

SILENCE_THRESHOLD = 350
SILENCE_DURATION = 1.5
MAX_LISTEN_TIME = 15
START_TIMEOUT = 8

MAX_HISTORY = 10
MAX_MEMORIES = 100

UNO_PORT = os.environ.get("NOVA_UNO_PORT", "COM10")
UNO_BAUD_RATE = 115200

NOVA_STATE = "IDLE"
NOVA_STATE_MESSAGE = "NOVA is ready for your next command."
ws_broadcast_callback = None


def report_esp32_write_error(error):
    print(f"[ESP32 ERROR] Serial write failed: {error}")


esp32_writer = ESP32SerialWriter(
    connection_provider=lambda: globals().get("nova"),
    on_error=report_esp32_write_error,
)
speech_visualizer = SpeechProgressVisualizer(
    send_level=lambda level: esp32_writer.send_line(
        audio_level_command(level),
        wait=False,
    ),
    on_error=lambda error: print(f"[AUDIO VISUALIZER] {error}"),
)


def send_animation_state(state):
    command = animation_command_for_state(state)
    if command is not None:
        esp32_writer.send_line(command)


def iso_timestamp():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def set_state(state, message):
    global NOVA_STATE, NOVA_STATE_MESSAGE
    NOVA_STATE = state
    NOVA_STATE_MESSAGE = message
    print(f"[STATE] {state}: {message}")
    send_animation_state(state)
    display_payload = {
        "type": "state_update",
        "state": state,
        "message": message,
        "timestamp": iso_timestamp(),
        "model": MODEL,
    }
    if ws_broadcast_callback is not None:
        try:
            ws_broadcast_callback(display_payload)
        except Exception as error:
            print(f"[API] WebSocket broadcast failed: {error}")
    return display_payload


def set_ws_broadcast(callback):
    global ws_broadcast_callback
    ws_broadcast_callback = callback

# ==========================================
# STARTUP
# ==========================================

print("================================")
print("       NOVA MINI//AI")
print("================================")

# VOICE OUTPUT

def tts_idle():
    display_on_nova("IDLE")
    set_state("IDLE", "NOVA is ready for your next command.")


tts_worker = SerializedTTS(
    engine_factory=pyttsx3.init,
    on_idle=tts_idle,
    on_error=lambda error: print(f"[VOICE ERROR] {error}"),
    on_playback_start=speech_visualizer.start,
    on_playback_end=lambda text: speech_visualizer.stop(),
)

def speak_async(text):
    try:
        tts_worker.say(text)
    except RuntimeError as error:
        print(f"[VOICE ERROR] {error}")


# ==========================================
# PERSISTENT MEMORY
# ==========================================

memory_manager = MemoryManager(MEMORY_FILE, max_memories=MAX_MEMORIES)
memory = memory_manager.memories

uno = UnoController(
    port=UNO_PORT,
    baud_rate=UNO_BAUD_RATE,
)
uno.start()


def broadcast_uno_telemetry(telemetry):
    if ws_broadcast_callback is not None:
        try:
            ws_broadcast_callback({
                "type": "hardware_update",
                "controller": "uno",
                "telemetry": telemetry,
                "timestamp": iso_timestamp(),
            })
        except Exception:
            pass


uno.set_telemetry_callback(broadcast_uno_telemetry)


def remember_fact(fact):
    return memory_manager.remember(fact)


def extract_memory(user_message):
    return memory_manager.extract_and_save(user_message)


# ==========================================
# CONVERSATION HISTORY
# ==========================================

conversation = []


def add_exchange(user_message, assistant_message):

    conversation.append({
        "role": "user",
        "content": user_message
    })

    conversation.append({
        "role": "assistant",
        "content": assistant_message
    })

    if len(conversation) > MAX_HISTORY:
        del conversation[:-MAX_HISTORY]


def get_system_prompt(prompt=""):

    relevant = memory_manager.relevant(prompt)
    saved_facts = "\n".join(
        f"- [{item['category']}] {item['key']} = {item['value']}"
        for item in relevant
    )

    if not saved_facts:
        saved_facts = "No saved memories yet."

    return (
        "You are NOVA, a personal desktop AI assistant. "
        "Be friendly, concise, and helpful. "
        "Understand follow-up questions using conversation history. "
        "Use saved memories when relevant. "
        "Never invent personal information. "
        "If something is unknown, say so.\n\n"
        "USER'S SAVED MEMORIES:\n"
        f"{saved_facts}"
    )


# ==========================================
# ESP32 SERIAL CONNECTION
# ==========================================

nova = None
esp32_connected = False
try:
    nova = serial.Serial(PORT, BAUD_RATE, timeout=1, write_timeout=0.1)
    time.sleep(2)
    esp32_connected = True
    send_animation_state(NOVA_STATE)
    print("[SYSTEM] ESP32 connected.")
except (serial.SerialException, OSError) as error:
    nova = None
    esp32_connected = False
    print(f"[SYSTEM] ESP32 unavailable on {PORT}: {error}")
print(f"[SYSTEM] AI model: {MODEL}")
print(f"[SYSTEM] Loaded {len(memory)} saved memories.")
print("[SYSTEM] Voice output initialized.")
print(f"[SYSTEM] Conversation capacity: {MAX_HISTORY // 2} exchanges.")
print("[SYSTEM] Automatic memory enabled.")
uno_status = uno.get_status()
if uno_status["connected"]:
    print(f"[SYSTEM] UNO connected on {UNO_PORT}.")
else:
    print(f"[SYSTEM] UNO unavailable on {UNO_PORT}; reconnecting in background.")

# BUTTON EVENT AND SESSION LOCK

button_event = threading.Event()
voice_session_lock = threading.Lock()
shutdown_event = threading.Event()


def receive_messages():

    while not shutdown_event.is_set():

        if nova is None or not nova.is_open:
            time.sleep(1)
            continue

        try:

            message = nova.readline().decode(
                "utf-8", errors="ignore"
            ).strip()

            if message == "NOVA STATE CHANGED":

                print("\n[BUTTON] Physical button pressed!")
                if not queue_button_event_if_idle(
                    button_event,
                    voice_session_lock,
                    lambda: tts_worker.active,
                ):
                    print("[BUTTON] NOVA is busy. Ignoring button press.")
                if ws_broadcast_callback is not None:
                    ws_broadcast_callback({
                        "type": "hardware_update",
                        "controller": "esp32",
                        "event": "button_pressed",
                        "timestamp": iso_timestamp(),
                    })

            elif message:
                print(f"\n[ESP32] {message}")

        except (serial.SerialException, OSError, TypeError):
            break


receiver = threading.Thread(
    target=receive_messages,
    daemon=True
)

receiver.start()


def esp32_reconnect_loop():
    global nova, esp32_connected
    while not shutdown_event.is_set():
        time.sleep(3)
        if shutdown_event.is_set():
            break
        if nova is not None and nova.is_open:
            esp32_connected = True
            continue
        try:
            reconnect = serial.Serial(
                PORT,
                BAUD_RATE,
                timeout=1,
                write_timeout=0.1,
            )
            time.sleep(1)
            nova = reconnect
            esp32_connected = True
            set_state("IDLE", "NOVA is ready for your next command.")
            print(f"[SYSTEM] ESP32 reconnected on {PORT}.")
        except (serial.SerialException, OSError) as error:
            esp32_connected = False


esp32_reconnect_worker = threading.Thread(
    target=esp32_reconnect_loop,
    daemon=True,
)
esp32_reconnect_worker.start()


# ==========================================
# LCD DISPLAY
# ==========================================

def display_on_nova(message):

    if nova is None or not nova.is_open:
        return

    message = message.replace("\n", " ").strip()

    command = f"DISPLAY:{message[:80]}"
    if esp32_writer.send_line(command):
        print(f"[ESP32 TX] {command}")


# ==========================================
# VOSK SPEECH RECOGNITION
# ==========================================

speech_model = None
mic_index = None


def initialize_microphone():

    global speech_model, mic_index

    if speech_model is None:

        print("[VOICE] Loading speech recognition model...")
        speech_model = Model(str(VOSK_MODEL_PATH))

    if mic_index is None:

        devices = sd.query_devices()

        for index, device in enumerate(devices):

            if (
                MIC_NAME.lower() in device["name"].lower()
                and device["max_input_channels"] > 0
            ):

                mic_index = index
                break

        if mic_index is None:
            raise RuntimeError(
                f"Microphone '{MIC_NAME}' not found."
            )

        print(
            f"[VOICE] Microphone: "
            f"{devices[mic_index]['name']}"
        )


def listen():

    try:
        set_state("LISTENING", "Listening... Speak now!")

        initialize_microphone()

        device_info = sd.query_devices(mic_index, "input")
        capture_rate, channels = get_capture_settings(device_info)

        recognizer = KaldiRecognizer(
            speech_model,
            capture_rate
        )

        print("\n[VOICE] Listening...")
        print("[VOICE] Speak now!")

        display_on_nova("LISTENING...")

        recognized_segments = []
        speech_detected = False

        last_speech_time = None
        listen_start = time.monotonic()

        with sd.RawInputStream(
            samplerate=capture_rate,
            blocksize=4000,
            device=mic_index,
            dtype="int16",
            channels=channels
        ) as stream:

            while True:

                data, overflowed = stream.read(4000)

                audio_bytes = bytes(data)
                audio = mono_audio(audio_bytes, channels)
                audio_bytes = audio.tobytes()

                audio_level = np.sqrt(
                    np.mean(audio.astype(np.float32) ** 2)
                )

                now = time.monotonic()

                if audio_level > SILENCE_THRESHOLD:

                    speech_detected = True
                    last_speech_time = now

                if recognizer.AcceptWaveform(audio_bytes):

                    result = json.loads(
                        recognizer.Result()
                    )

                    text = result.get("text", "")

                    if text:
                        recognized_segments.append(text)

                else:

                    partial = json.loads(
                        recognizer.PartialResult()
                    )

                    if partial.get("partial"):

                        print(
                            "\r[VOICE] " +
                            partial["partial"] + "   ",
                            end="",
                            flush=True
                        )

                if (
                    not speech_detected
                    and now - listen_start > START_TIMEOUT
                ):

                    print("\n[VOICE] No speech detected.")
                    break

                if (
                    speech_detected
                    and last_speech_time is not None
                    and now - last_speech_time > SILENCE_DURATION
                ):
                    break

                if now - listen_start > MAX_LISTEN_TIME:
                    break

        final_result = json.loads(
            recognizer.FinalResult()
        )

        final_text = final_result.get("text", "")

        if final_text:
            recognized_segments.append(final_text)

        recognized_text = " ".join(
            recognized_segments
        ).strip()

        if recognized_text:

            print(f"\n[YOU - VOICE] {recognized_text}")
            set_state("TRANSCRIBING", "Transcribing speech...")
            return recognized_text

        print("\n[VOICE] No recognizable speech.")
        set_state("IDLE", "NOVA is ready for your next command.")
        return ""

    except Exception as error:

        print(f"\n[VOICE ERROR] {error}")
        set_state("ERROR", f"Microphone unavailable: {error}")
        return ""


# ==========================================
# OLLAMA AI
# ==========================================

def ask_nova(prompt):

    # Detect and save supported facts before generating
    # the response, so the new fact is available immediately.
    extract_memory(prompt)

    messages = [
        {
            "role": "system",
            "content": get_system_prompt(prompt)
        }
    ]

    messages.extend(conversation)

    messages.append({
        "role": "user",
        "content": prompt
    })

    payload = {
        "model": MODEL,
        "messages": messages,
        "stream": False
    }

    request = urllib.request.Request(
        OLLAMA_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json"
        }
    )

    try:

        with urllib.request.urlopen(
            request,
            timeout=180
        ) as response:

            result = json.loads(
                response.read().decode("utf-8")
            )

        answer = result["message"]["content"]

        add_exchange(prompt, answer)

        print(
            f"[MEMORY] Conversation history: "
            f"{len(conversation) // 2} exchanges."
        )

        return answer

    except (
        urllib.error.URLError,
        KeyError,
        ValueError
    ) as error:

        return f"AI error: {error}"


# ==========================================
# PROCESS USER MESSAGE
# ==========================================

def process_message(prompt):

    display_on_nova("THINKING...")
    set_state("THINKING", "Processing your request...")

    print("\n[NOVA] Thinking...")

    answer = ask_nova(prompt)

    print(f"\nNOVA > {answer}")

    display_on_nova(answer)

    print("[NOVA] Speaking...")
    set_state("SPEAKING", "NOVA is speaking...")

    speak_async(answer)
    return answer


# ==========================================
# PHYSICAL BUTTON LISTENER
# ==========================================

def button_listener():

    while not shutdown_event.is_set():

        if not button_event.wait(timeout=0.2):
            continue

        button_event.clear()

        if not voice_session_lock.acquire(blocking=False):

            print("[BUTTON] NOVA is busy. Ignoring button press.")
            continue

        try:

            print("\n[BUTTON] Activating voice input!")

            prompt = listen()

            if prompt:
                process_message(prompt)
            else:
                display_on_nova("IDLE")

        finally:
            voice_session_lock.release()


button_worker = threading.Thread(
    target=button_listener,
    daemon=True
)

button_worker.start()


def shutdown_nova():
    shutdown_event.set()
    button_event.set()
    tts_worker.close()
    speech_visualizer.close()
    uno.disconnect()
    if nova is not None and nova.is_open:
        nova.close()
    receiver.join(timeout=2)
    set_state("DISCONNECTED", "NOVA backend is shutting down.")


if "--api" in sys.argv:
    from api_server import run_api_server
    run_api_server(nova_module=sys.modules[__name__])
    shutdown_nova()
    raise SystemExit(0)


# ==========================================
# MAIN LOOP
# ==========================================

print("\n[SYSTEM] NOVA is ready!")

print("\nCOMMANDS:")
print("  /listen          Voice input")
print("  /memory          View saved memories")
print("  /memory CATEGORY View memories by category")
print("  /memory search TEXT")
print("  /memory stats")
print("  /memory export")
print("  /remember TEXT   Save a memory")
print("  /forget TEXT     Remove matching memories")
print("  /forget          Clear all memories")
print("  /clear           Clear conversation")
print("  /uno status      UNO connection status")
print("  /uno distance    Latest ultrasonic reading")
print("  /uno servo ANGLE Set UNO servo angle")
print("  exit             Shutdown NOVA")


pending_forget_all = False

try:

    while True:

        prompt = input("\nYOU > ").strip()

        if not prompt:
            continue

        command = prompt.lower()

        if pending_forget_all:
            pending_forget_all = False
            if command in ["yes", "confirm", "y"]:
                memory_manager.clear()
                print("[SYSTEM] Permanent memories cleared.")
            else:
                print("[SYSTEM] Memory clear cancelled.")
            continue

        if command in ["exit", "quit"]:
            break

        if command == "/clear":

            conversation.clear()

            print("[SYSTEM] Conversation history cleared.")
            continue

        if command == "/memory":
            if memory_manager.memories:
                print("\n[NOVA MEMORY]")
                for index, item in enumerate(memory_manager.memories, 1):
                    print(
                        f"{index}. [{item['category']}] "
                        f"{item['key']} = {item['value']}"
                    )
            else:
                print("[SYSTEM] No saved memories.")
            continue

        if command.startswith("/memory "):
            argument = prompt[len("/memory "):].strip()
            argument_lower = argument.lower()

            if argument_lower == "stats":
                stats = memory_manager.stats()
                print(f"\n[SYSTEM] Total memories: {stats['total']}")
                for category in sorted(stats["categories"]):
                    count = stats["categories"][category]
                    if count:
                        print(f"{category}: {count}")
                print(f"Last updated: {stats['last_updated'] or 'Never'}")
                continue

            if argument_lower == "export":
                export_file = memory_manager.export()
                print(f"[SYSTEM] Exported: {export_file}")
                continue

            if argument_lower.startswith("search"):
                query = argument[len("search"):].strip()
                matches = memory_manager.search(query)
                if matches:
                    print("\n[NOVA MEMORY SEARCH]")
                    for index, item in enumerate(matches, 1):
                        print(
                            f"{index}. [{item['category']}] "
                            f"{item['key']} = {item['value']}"
                        )
                else:
                    print("[SYSTEM] No matching memories.")
                continue

            matches = memory_manager.list_category(argument_lower)
            if matches:
                print(f"\n[NOVA MEMORY: {argument_lower.upper()}]")
                for index, item in enumerate(matches, 1):
                    print(
                        f"{index}. {item['key']} = {item['value']}"
                    )
            else:
                print(f"[SYSTEM] No memories in category '{argument_lower}'.")
            continue

        if command.startswith("/remember "):

            fact = prompt[len("/remember "):].strip()

            if remember_fact(fact):
                print("[SYSTEM] Memory saved.")

            continue

        if command == "/forget":
            pending_forget_all = True
            print("[SYSTEM] Type 'yes' to confirm clearing all permanent memories.")
            continue

        if command.startswith("/forget "):
            target = prompt[len("/forget "):].strip()
            removed = memory_manager.forget_matches(target)
            if removed:
                print(f"[SYSTEM] Removed {removed} matching memory/memories.")
            else:
                print("[SYSTEM] No matching memory found.")

            continue

        if command == "/uno status":
            status = uno.get_status()
            print(
                f"[UNO] connected={status['connected']} "
                f"port={status['port']} "
                f"error={status['last_error'] or 'none'}"
            )
            continue

        if command == "/uno distance":
            distance = uno.get_distance()
            if distance is None:
                print("[UNO] No valid distance reading.")
            else:
                print(f"[UNO] Distance: {distance:.1f} cm")
            continue

        if command.startswith("/uno servo "):
            text = prompt[len("/uno servo "):].strip()
            try:
                angle = int(text)
            except ValueError:
                print("[UNO] Angle must be an integer from 0 to 180.")
                continue

            sent, message = uno.set_servo_angle(angle)
            print(f"[UNO] {message}")
            if sent:
                continue
            continue

        # MANUAL VOICE INPUT

        if command == "/listen":

            with voice_session_lock:

                prompt = listen()

                if prompt:
                    process_message(prompt)
                else:
                    display_on_nova("IDLE")

            continue

        # NORMAL TEXT INPUT

        with voice_session_lock:
            process_message(prompt)


except KeyboardInterrupt:

    print("\nShutting down...")

finally:

    shutdown_event.set()
    button_event.set()
    tts_worker.close()
    speech_visualizer.close()

    if nova is not None and nova.is_open:
        nova.close()

    uno.disconnect()
    receiver.join(timeout=2)

    print("NOVA disconnected.")
