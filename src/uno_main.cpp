#include <Arduino.h>
#include <Servo.h>

static const uint8_t TRIG_PIN = 5;
static const uint8_t ECHO_PIN = 6;
static const uint8_t SERVO_PIN = 9;

static const unsigned long TELEMETRY_INTERVAL_MS = 500;
static const unsigned long SERIAL_TIMEOUT_US = 30000;
static const unsigned long SERIAL_BAUD = 115200;
static const int MIN_SERVO_ANGLE = 0;
static const int MAX_SERVO_ANGLE = 180;

Servo novaServo;
int servoAngle = 90;
unsigned long lastTelemetryTime = 0;
String incomingJson = "";

bool readAngleFromJson(const String &json, int &angle) {
  const int angleIndex = json.indexOf("\"angle\"");
  if (angleIndex < 0) {
    return false;
  }

  const int colonIndex = json.indexOf(':', angleIndex);
  if (colonIndex < 0) {
    return false;
  }

  String number = "";
  for (int i = colonIndex + 1; i < json.length(); i++) {
    char c = json.charAt(i);
    if (c >= '0' && c <= '9') {
      number += c;
    } else if (number.length() > 0) {
      break;
    } else if (c == '-' || c == '+') {
      number += c;
    }
  }

  if (number.length() == 0) {
    return false;
  }

  angle = number.toInt();
  return true;
}

bool readActionIsSetServo(const String &json) {
  return json.indexOf("\"action\":\"set_servo\"") >= 0 ||
         json.indexOf("\"action\": \"set_servo\"") >= 0;
}

bool readJsonTypeIsCommand(const String &json) {
  return json.indexOf("\"type\":\"command\"") >= 0 ||
         json.indexOf("\"type\": \"command\"") >= 0;
}

float readDistanceCm() {
  digitalWrite(TRIG_PIN, LOW);
  delayMicroseconds(2);
  digitalWrite(TRIG_PIN, HIGH);
  delayMicroseconds(10);
  digitalWrite(TRIG_PIN, LOW);

  unsigned long pulseDuration = pulseIn(ECHO_PIN, HIGH, SERIAL_TIMEOUT_US);
  if (pulseDuration == 0) {
    return -1.0f;
  }

  float distance = pulseDuration * 0.0343f / 2.0f;
  if (distance < 2.0f || distance > 400.0f) {
    return -1.0f;
  }
  return distance;
}

void sendError(const char *code, const char *message) {
  Serial.print("{\"type\":\"error\",\"code\":\"");
  Serial.print(code);
  Serial.print("\",\"message\":\"");
  Serial.print(message);
  Serial.println("\"}");
}

void processCommand(const String &json) {
  if (!readJsonTypeIsCommand(json)) {
    sendError("invalid_type", "Expected command message");
    return;
  }

  if (!readActionIsSetServo(json)) {
    sendError("unknown_action", "Unknown command action");
    return;
  }

  int requestedAngle = 0;
  if (!readAngleFromJson(json, requestedAngle)) {
    sendError("invalid_angle", "Angle must be an integer from 0 to 180");
    return;
  }

  if (requestedAngle < MIN_SERVO_ANGLE || requestedAngle > MAX_SERVO_ANGLE) {
    sendError("invalid_angle", "Angle must be from 0 to 180");
    return;
  }

  servoAngle = requestedAngle;
  novaServo.write(servoAngle);

  Serial.print("{\"type\":\"ack\",\"action\":\"set_servo\",\"angle\":");
  Serial.print(servoAngle);
  Serial.println("}");
}

void processSerialInput() {
  while (Serial.available() > 0) {
    char c = Serial.read();

    if (c == '\n') {
      incomingJson.trim();
      if (incomingJson.length() > 0) {
        if (incomingJson.length() > 256) {
          sendError("invalid_message", "Command exceeds 256 characters");
        } else {
          processCommand(incomingJson);
        }
      }
      incomingJson = "";
    } else if (c != '\r') {
      if (incomingJson.length() < 256) {
        incomingJson += c;
      }
    }
  }
}

void sendTelemetry() {
  float distance = readDistanceCm();
  bool valid = distance >= 0.0f;

  Serial.print("{\"type\":\"telemetry\",\"distance_cm\":");
  if (valid) {
    Serial.print(distance, 1);
  } else {
    Serial.print("null");
  }
  Serial.print(",\"servo_angle\":");
  Serial.print(servoAngle);
  Serial.print(",\"sensor_valid\":");
  Serial.print(valid ? "true" : "false");
  Serial.println("}");
}

void setup() {
  Serial.begin(SERIAL_BAUD);
  pinMode(TRIG_PIN, OUTPUT);
  pinMode(ECHO_PIN, INPUT);
  digitalWrite(TRIG_PIN, LOW);

  novaServo.attach(SERVO_PIN);
  novaServo.write(servoAngle);

  Serial.println("{\"type\":\"status\",\"status\":\"ready\",\"servo_angle\":90}");
}

void loop() {
  processSerialInput();

  unsigned long now = millis();
  if (now - lastTelemetryTime >= TELEMETRY_INTERVAL_MS) {
    lastTelemetryTime = now;
    sendTelemetry();
  }
}
