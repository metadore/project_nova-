# NOVA Hardware and Wiring

This guide documents the pin assignments used by the firmware in this
repository. Disconnect USB and external power before wiring. Do not connect
components while a board is powered.

## ESP32 DOIT DevKit V1

| Component | ESP32 connection |
| --- | --- |
| I2C LCD SDA | GPIO 21 |
| I2C LCD SCL | GPIO 22 |
| Momentary button | GPIO 18 to GND |
| RGB LED red channel | GPIO 25 through a current-limiting resistor |
| RGB LED green channel | GPIO 26 through a current-limiting resistor |
| RGB LED blue channel | GPIO 27 through a current-limiting resistor |

The button input uses the ESP32's internal pull-up, so connect the switch
between GPIO 18 and GND. The firmware expects a 16x2 I2C LCD at address
`0x27`; LCD backpacks with another address may not work without a firmware
change.

Use an RGB LED arrangement compatible with the firmware's active-high output
behavior, and include a suitable current-limiting resistor for each color
channel.

## Arduino UNO R4 Minima

| Component | UNO R4 connection |
| --- | --- |
| Ultrasonic sensor TRIG | D5 |
| Ultrasonic sensor ECHO | D6 |
| SG90 servo signal | D9 |

Connect the ultrasonic sensor's power and ground according to that sensor's
documentation. The firmware reads distance telemetry and reports invalid or
out-of-range readings as unavailable.

## Servo power

Power the SG90 from a separate, regulated 5V supply with enough current for
the servo. Connect the supply ground to UNO R4 GND so the signal has a common
reference. Connect the servo signal wire to D9. Do not power the servo from an
ESP32 GPIO or assume the board's USB supply can safely provide its load.

## Voltage and GPIO safety

- ESP32 GPIO is 3.3V logic and is not 5V tolerant. Never apply a 5V signal to
  an ESP32 GPIO. Use appropriate level shifting where needed.
- Check the LCD backpack's supply and I2C pull-up voltage before connecting it
  to the ESP32. A 5V pull-up on SDA/SCL can damage the ESP32; use compatible
  3.3V pull-ups or a suitable I2C level shifter.
- Keep each signal within the voltage and current limits documented for its
  board and peripheral. Use current-limiting resistors for LED channels.
- Keep the servo's external supply positive rail separate from board GPIO.
  Connect grounds as described above; do not connect supply rails together
  unless you have verified the board's power requirements.
- Inspect polarity and wiring before reconnecting USB or external power.
