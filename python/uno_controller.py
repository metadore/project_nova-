import json
import os
import threading
import time
from pathlib import Path

import serial


class UnoController:
    def __init__(self, port=None, baud_rate=115200, reconnect_interval=3.0):
        self.port = (
            os.environ.get("NOVA_UNO_PORT", "COM10") if port is None else port
        )
        self.baud_rate = baud_rate
        self.reconnect_interval = reconnect_interval

        self._serial = None
        self._reader_thread = None
        self._reconnect_thread = None
        self._stop_event = threading.Event()
        self._state_lock = threading.Lock()
        self._write_lock = threading.Lock()

        self.connected = False
        self.last_error = None
        self.last_message = None
        self.last_telemetry = None
        self.last_ack = None
        self.last_error_message = None
        self._last_update = None
        self._telemetry_callback = None

    def set_telemetry_callback(self, callback):
        self._telemetry_callback = callback

    def connect(self):
        with self._state_lock:
            if self._serial is not None and self._serial.is_open:
                return True

        try:
            connection = serial.Serial(
                self.port,
                self.baud_rate,
                timeout=0.5,
                write_timeout=1.0,
            )
            time.sleep(1.5)
        except (serial.SerialException, OSError) as error:
            with self._state_lock:
                self.connected = False
                self.last_error = str(error)
            print(f"[UNO] {self.port} unavailable: {error}")
            return False

        with self._state_lock:
            self._serial = connection
            self.connected = True
            self.last_error = None

        print(f"[UNO] Connected to {self.port} at {self.baud_rate} baud.")

        if self._reader_thread is None or not self._reader_thread.is_alive():
            self._reader_thread = threading.Thread(
                target=self._read_loop,
                daemon=True,
            )
            self._reader_thread.start()
        return True

    def disconnect(self):
        self._stop_event.set()
        with self._state_lock:
            connection = self._serial
            self._serial = None
            self.connected = False

        if connection is not None:
            try:
                if connection.is_open:
                    connection.close()
            except (serial.SerialException, OSError):
                pass

        if self._reconnect_thread is not None and self._reconnect_thread.is_alive():
            self._reconnect_thread.join(timeout=1.0)
        print("[UNO] Disconnected.")

    def start(self):
        self._stop_event.clear()
        if not self.connect():
            self._start_reconnect_loop()
        return self.connected

    def _start_reconnect_loop(self):
        if self._reconnect_thread is not None and self._reconnect_thread.is_alive():
            return
        self._reconnect_thread = threading.Thread(
            target=self._reconnect_loop,
            daemon=True,
        )
        self._reconnect_thread.start()

    def _reconnect_loop(self):
        while not self._stop_event.is_set():
            time.sleep(self.reconnect_interval)
            if self._stop_event.is_set():
                break
            with self._state_lock:
                already_connected = self.connected
            if not already_connected:
                self.connect()

    def _read_loop(self):
        while not self._stop_event.is_set():
            with self._state_lock:
                connection = self._serial
            if connection is None:
                break

            try:
                raw = connection.readline()
                if not raw:
                    continue
                line = raw.decode("utf-8", errors="replace").strip()
                if not line:
                    continue
                self._process_line(line)
            except (serial.SerialException, OSError) as error:
                with self._state_lock:
                    self.connected = False
                    self._serial = None
                    self.last_error = str(error)
                print(f"[UNO] Connection lost: {error}")
                try:
                    connection.close()
                except (serial.SerialException, OSError):
                    pass
                self._start_reconnect_loop()
                break

    def _process_line(self, line):
        try:
            message = json.loads(line)
        except json.JSONDecodeError:
            with self._state_lock:
                self.last_error = "Malformed JSON from UNO"
                self.last_message = line
            print(f"[UNO] Malformed JSON: {line}")
            return

        if not isinstance(message, dict) or "type" not in message:
            with self._state_lock:
                self.last_error = "Invalid UNO message"
            print("[UNO] Invalid JSON message structure.")
            return

        now = time.time()
        with self._state_lock:
            self.last_message = message
            self._last_update = now
            self.last_error = None

            message_type = message["type"]
            if message_type == "telemetry":
                distance = message.get("distance_cm")
                angle = message.get("servo_angle")
                sensor_valid = message.get("sensor_valid")
                if (
                    distance is not None
                    and (not isinstance(distance, (int, float)) or isinstance(distance, bool))
                ):
                    distance = None
                    sensor_valid = False
                if (
                    angle is not None
                    and (not isinstance(angle, int) or isinstance(angle, bool)
                         or angle < 0 or angle > 180)
                ):
                    angle = None
                self.last_telemetry = {
                    "distance_cm": distance,
                    "servo_angle": angle,
                    "sensor_valid": bool(sensor_valid and distance is not None),
                }
            elif message_type == "ack":
                self.last_ack = message
            elif message_type == "error":
                self.last_error_message = message
            elif message_type == "status":
                pass

        if message["type"] == "telemetry" and self._telemetry_callback is not None:
            try:
                self._telemetry_callback(self.last_telemetry)
            except Exception:
                pass

    def get_status(self):
        with self._state_lock:
            telemetry = dict(self.last_telemetry) if self.last_telemetry else None
            return {
                "port": self.port,
                "baud_rate": self.baud_rate,
                "connected": self.connected,
                "last_error": self.last_error,
                "last_message": dict(self.last_message) if isinstance(self.last_message, dict) else self.last_message,
                "telemetry": telemetry,
                "last_ack": dict(self.last_ack) if self.last_ack else None,
            }

    def get_distance(self):
        with self._state_lock:
            if not self.last_telemetry:
                return None
            if not self.last_telemetry["sensor_valid"]:
                return None
            return self.last_telemetry["distance_cm"]

    def set_servo_angle(self, angle):
        if isinstance(angle, bool) or not isinstance(angle, (int, float)):
            return False, "Angle must be an integer from 0 to 180"
        angle = int(angle)
        if angle < 0 or angle > 180:
            return False, "Angle must be from 0 to 180"

        with self._state_lock:
            connection = self._serial
            connected = self.connected
        if not connected or connection is None or not connection.is_open:
            return False, "UNO is not connected"

        command = {
            "type": "command",
            "action": "set_servo",
            "angle": angle,
        }
        payload = json.dumps(command, separators=(",", ":")).encode("utf-8") + b"\n"

        try:
            with self._write_lock:
                connection.write(payload)
                connection.flush()
            return True, f"Servo command sent: {angle} degrees"
        except (serial.SerialException, OSError) as error:
            return False, f"Failed to send servo command: {error}"


def connect_uno(port=None, baud_rate=115200):
    if port is None:
        port = os.environ.get("NOVA_UNO_PORT", "COM10")
    if UNO_INSTANCE.port != port or UNO_INSTANCE.baud_rate != baud_rate:
        UNO_INSTANCE.port = port
        UNO_INSTANCE.baud_rate = baud_rate
    return UNO_INSTANCE.start()


UNO_INSTANCE = UnoController()


def disconnect_uno():
    return UNO_INSTANCE.disconnect()


def get_uno_status():
    return UNO_INSTANCE.get_status()


def get_distance():
    return UNO_INSTANCE.get_distance()


def set_servo_angle(angle):
    return UNO_INSTANCE.set_servo_angle(angle)
