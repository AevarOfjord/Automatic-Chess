# Firmware flash and identity

Two Arduino sketches, each in its own folder so they do not concatenate:

| Sketch | Flash onto |
|--------|------------|
| `firmware/esp32_gateway/` | USB gateway ESP32 |
| `firmware/esp32_arm_receiver/` | each arm ESP32 (twice) |

## 1. Set real MACs

Edit `firmware/robot_ids.h` (or drop `robot_ids.local.h` in the sketch folder).

Then sync copies into both sketches:

```
make firmware-sync
```

Placeholder `0xAA…` / `0xFF…` values will not route on hardware. The sketches print a warning at boot while placeholders remain.

## 2. Flash the arms

In `esp32_arm_receiver.ino` set:

```
#define ARM_ID "WHITE"
```

flash, then change to `"BLACK"` and flash the other board. `GATEWAY_MAC` must match the gateway ESP32.

## 3. Safety pins

| GPIO | Role |
|------|------|
| 32 | E-stop (LOW = pressed) |
| 23 | Magnet driver |
| 27 | **SERVO_ENABLE** — HIGH enables the 5–6 V servo rail via MOSFET/relay |

Servos stay detached and GPIO 27 stays LOW until the PC sends `HOME`. E-stop and `STOP` drop the rail and the magnet. A 20 s motion watchdog faults a stuck trajectory.

Wire GPIO 27 to a high-side switch on the servo PSU. Do not power servos from the ESP32 5 V pin.
