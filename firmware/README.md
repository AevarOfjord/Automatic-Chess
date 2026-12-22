# Firmware flash and identity

Two Arduino sketches, each in its own folder so they do not concatenate:

| Sketch | Flash onto |
|--------|------------|
| `firmware/esp32_gateway/` | USB gateway ESP32 |
| `firmware/esp32_arm_receiver/` | each arm ESP32 (twice) |

## 1. Set real MACs

Flash every board once with the placeholders. At boot it prints its own address on the serial
monitor (115200 baud), such as `WHITE_ARM_MAC {0x24, 0x6F, …}`. Then edit `firmware/robot_ids.h` (or drop `robot_ids.local.h` in the sketch folder).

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

flash (again), then change to `"BLACK"` and flash the other board. `GATEWAY_MAC` must match the gateway ESP32.

## 3. Safety pins

| GPIO | Role |
|------|------|
| 32 | E-stop, normally closed to GND (LOW = healthy, HIGH = pressed or broken wire) |
| 23 | Magnet driver |
| 27 | **SERVO_ENABLE** — HIGH enables the 5–6 V servo rail via MOSFET/relay |

Servos stay detached and GPIO 27 stays LOW until the PC sends `HOME` with `{"at_rest": true}`, which it does only after a person confirms the arm is in the rest pose. E-stop, `STOP`, and faults drop the rail and the magnet, and the arm then needs that confirmation again. A 20 s motion watchdog faults a stuck trajectory. The magnet switches off after 60 s without a command.

Flash both arms and update the PC software together: an older PC version cannot home arms running this firmware.

Wire GPIO 27 and the emergency stop as shown in [wiring](../docs/wiring.md#emergency-stop). The button must cut servo power without the ESP32. Do not power servos from the ESP32 5 V pin.
