# Wiring diagram

Pin numbers match the defaults in `firmware/esp32_arm_receiver/` and
`firmware/esp32_gateway/`. Change the sketch constants if you reassign pins.

---

## 1. System overview

```
                         ┌──────────────────────┐
                         │   PC (chess_robot)   │
                         │  USB serial 115200   │
                         └──────────┬───────────┘
                                    │ USB
                         ┌──────────▼───────────┐
                         │  ESP32 GATEWAY       │
                         │  (USB ↔ ESP-NOW)     │
                         └─────┬──────────┬─────┘
                    ESP-NOW    │          │    ESP-NOW
              ┌────────────────┘          └────────────────┐
              │                                            │
   ┌──────────▼──────────┐                      ┌──────────▼──────────┐
   │ ESP32 ARM WHITE     │                      │ ESP32 ARM BLACK     │
   │ #define ARM_ID      │                      │ #define ARM_ID      │
   │   "WHITE"           │                      │   "BLACK"           │
   └──────────┬──────────┘                      └──────────┬──────────┘
              │                                            │
     J1 J2 J3 │ magnet / sensors / e-stop         same as white
              ▼                                            ▼
         WHITE 3R arm                               BLACK 3R arm
```

| Node | Role |
|------|------|
| **PC** | Chess, planning, IK, JSON commands |
| **Gateway ESP32** | USB serial ↔ ESP-NOW; does **not** decide DONE |
| **Arm ESP32 ×2** | Motion, magnet, home/estop/pickup; emits DONE/FAULT |

Radio delivery is not completion — only the arm reports `DONE` / `FAULT`.

---

## 2. Power distribution

One closed 12 V desktop supply feeds everything except the gateway, which runs from the PC's USB port.
You do not need to wire mains voltage.

```
  12 V supply (≥10 A) ── 15 A fuse ──┬── 12→6 V converter, WHITE ── 10 A fuse ── relay contact ──┬── J1 J2 J3 V+
                                     │                                                           └── 1000 µF to GND
                                     ├── 12→6 V converter, BLACK ── 10 A fuse ── relay contact ──┬── J1 J2 J3 V+
                                     │                                                           └── 1000 µF to GND
                                     ├── 12→5 V converter ── VIN (5V pin) of both arm ESP32s
                                     ├── both magnets (+)
                                     └── e-stop NC contact 1 ── both relay coils (+)

  PC USB ── gateway ESP32

  ★ All grounds join at one point next to the 12 V supply: converters, servos, magnets, both arm ESP32s.
```

| Rail | Size it for | Wire |
|------|-------------|------|
| 12 V | **10 A or more** for both arms | 1.5 mm² |
| 6 V servo rail, one per arm | **10 A or more**: three MG995s that start or stall together | 0.75–1 mm² to the arm, 0.25–0.34 mm² to each servo |
| 5 V logic | 2 A for two ESP32s | 0.25 mm² |
| Magnet, 12 V | about 0.3 A each; check your magnet's label | 0.25 mm² |

- The servo makers give no reliable stall current for MG995 copies. 10 A per arm is an allowance, not a measurement.
- Set and measure an adjustable converter at **6.0 V before** you connect a servo. MG995s take 4.8 to 7.2 V.
- Never power servos from an ESP32's 5 V pin or from USB.
- Do not plug an arm ESP32 into USB while its VIN is powered, unless your board allows both. Switch the 12 V off to flash it.
- Capacitors have a polarity: stripe to ground.

---

## 3. Gateway ESP32

No joint I/O — only USB and Wi‑Fi (ESP-NOW).

```
  PC USB  ──►  ESP32 USB (or UART0 if using external USB-serial)

  Sketch: firmware/esp32_gateway/esp32_gateway.ino
  Serial.begin(115200)

  Peers (edit before flash):
    WHITE_ARM_MAC[] = { ... }   // real MAC of white arm ESP32
    BLACK_ARM_MAC[] = { ... }   // real MAC of black arm ESP32
```

| Connection | Notes |
|------------|--------|
| USB to PC | Default COM port in software: `COM3` (override with `--port`) |
| Antenna / Wi‑Fi | STA mode; same channel as arms |

---

## 4. Arm ESP32 pin map (WHITE and BLACK identical)

Flash `firmware/esp32_arm_receiver/` twice:

1. `#define ARM_ID "WHITE"` + set `GATEWAY_MAC[]`
2. `#define ARM_ID "BLACK"` + same `GATEWAY_MAC[]`

### GPIO table (default sketch — MG995 PWM servos)

Absolute-position servos: **one PWM signal per joint, no DIR / ENABLE / home switches.**

| Signal | GPIO | Direction | Connects to |
|--------|------|-----------|-------------|
| **J1 signal** | **13** | OUT (PWM) | Shoulder MG995 signal |
| **J2 signal** | **25** | OUT (PWM) | Elbow MG995 signal |
| **J3 signal** | **26** | OUT (PWM) | Wrist MG995 signal |
| **E-STOP** | **32** | IN pull-up | E-stop **normally closed** contact → GND. LOW = healthy, HIGH = pressed or broken wire (fault) |
| **PICKUP sensor** | **33** | IN pull-up | Sensor → GND when piece detected |
| **MAGNET** | **23** | OUT | Magnet driver input (HIGH = on) |
| **SERVO_ENABLE** | **27** | OUT | Driver for the servo-power relay coil (HIGH = on), with a 10 kΩ pulldown to GND. LOW on power-up, e-stop, STOP, and fault. |
| **GND** | GND | — | Common with servos, supplies, switches |
| **3V3 / 5V** | — | — | Logic only; not servo power |

The firmware maps each logical joint angle to a servo pulse width via the
`jointCal` table (`midUs` / `usPerDeg` / `dir`); tune those per servo so the
commanded angle matches the true mechanical angle.

### Per-joint wiring (one joint shown; repeat for J1/J2/J3)

```
   ESP32 GPIO (13 / 25 / 26) ──► MG995 signal (orange)
                    6 V servo rail (+)  ──► MG995 V+ (red)
                    common GND        ──► MG995 GND (brown)

   ★ Servo power comes from the PSU, never the ESP32 5V pin.
   ★ Tie servo-PSU GND to ESP32 GND so the PWM signal shares a reference.
```

### Emergency stop

> **Changed:** earlier versions expected a switch that *closes* when pressed.
> The firmware now expects one that *opens*. With the old switch, or with
> nothing on GPIO 32, the arm reports `emergency stop` and stays unpowered.

Use one **latching** (push to lock, twist to release) button with **two normally
closed (NC) contacts**. One button stops both arms.

```
   Contact 1: cuts servo power without any software

   relay coil supply (+) ──[ NC contact 1 ]──┬── WHITE relay coil (+)
                                             └── BLACK relay coil (+)

   Each arm:   relay coil (−) ── transistor / logic-level MOSFET ── GND
                                      ▲ gate
               GPIO 27 ── 220 Ω ──────┤
                                      └── 10 kΩ ── GND
               flyback diode across the coil (stripe to +)

               6 V (+) ── 10 A fuse ──[ relay NO contact ]── J1, J2, J3 V+

   Contact 2: tells both ESP32s, and proves the wire is intact

   WHITE GPIO 32 ──┬──[ NC contact 2 ]── GND
   BLACK GPIO 32 ──┘
               each GPIO 32: 4.7 kΩ to 3V3, 100 nF to GND, close to the ESP32
```

- Pressing the button, unplugging it, or breaking a wire **opens** the circuit.
  Contact 1 then drops the relays even if an ESP32 has crashed.
- Do **not** run the servo current through the button. Six MG995s can draw more
  than a button contact is rated for, so the button switches only the relay coils.
- Use a relay whose contacts are rated for the arm's stall current on **DC**.
  Check your servo's datasheet; allow about 10 A for three MG995s.
- A ready-made relay module works if it is **active high** and contact 1 feeds
  its coil supply.
- The 10 kΩ pulldown keeps servo power off while an ESP32 resets, when GPIO 27
  floats. Put another one on GPIO 23 so the magnet stays off too.
- A wire shorted to GND on contact 2 is not detected, so test the button
  regularly. Contact 1 still cuts power in that case.
- **Press the button before switching the servo supply off or on.** The ESP32
  cannot see that supply. If it drops out and returns while an arm is homed, the
  servos jump back to their last target at full speed. The same goes for a loose
  wire on contact 1.
- Releasing the button never restarts an arm. Each arm must be placed at rest
  and homed again.
- The servos go limp when power is cut. The arms move in a flat plane, so they
  do not fall, but they can coast briefly.

### Pickup sensor

A bare TCRT5000 next to the magnet. It holds an infrared LED (blue or clear lens) and a phototransistor (black lens).

```
   3V3 ── 220 Ω ── LED anode      LED cathode ── GND

   3V3 ── 470 Ω ── 10 kΩ trimmer ──┬── GPIO 33
                                   └── transistor collector      emitter ── GND
```

A white puck rim under the sensor reflects light, the transistor conducts, and GPIO 33 goes **LOW** (`pickup=true`).
Check the pins with your part's datasheet, and look at the LED through a phone camera: it should glow faintly.

Set the trimmer with a multimeter on GPIO 33, under the lighting you will play in:

- with the magnet centred over a puck: below **0.5 V**
- over an empty light cell, an empty dark cell, and at rest: above **2.8 V**

More resistance makes it more sensitive. The sensor sees that a puck is **under** the magnet, not that the magnet holds it.
Without a sensor, leave GPIO 33 open and set `CHESS_ROBOT_PICKUP_SENSOR=0` on the PC.

### Electromagnet

```
   12 V ──┬── magnet ──┬── MOSFET drain (IRLZ44N, middle pin and tab)
          └─ 1N4007 ───┘        source ── GND
             stripe to 12 V

   GPIO 23 ── 220 Ω ──┬── MOSFET gate
                      └── 10 kΩ ── GND
```

HIGH switches the magnet on. The relay coil on GPIO 27 uses the same circuit with its own MOSFET, 220 Ω, 10 kΩ and diode,
except that its supply comes through e-stop contact 1.

These magnets are not made to stay on for long. The firmware switches the magnet off after 60 s without a command.
If it gets too hot to touch during play, pause the game and use a magnet rated for continuous duty.

---

## 5. Full arm cable sketch (one arm)

```
                    ┌──────────────────────────────────────┐
                    │           ESP32 (ARM)                │
                    │                                      │
   Gateway ESP-NOW  │  Wi-Fi antenna                       │
                    │                                      │
         13 ────────┼─► J1 signal ──► Shoulder MG995       │
         25 ────────┼─► J2 signal ──► Elbow MG995          │
         26 ────────┼─► J3 signal ──► Wrist MG995          │
                    │                                      │
         32 ────────┼─► E-stop NC contact (open = stop)   │
         33 ────────┼─► Pickup sensor                      │
         23 ────────┼─► Magnet driver                      │
         27 ────────┼─► Servo-rail enable (MOSFET/relay)   │
        GND ────────┼─► common ground (servos + logic)     │
                    └──────────────────────────────────────┘

   Servo V+ (red) goes to the 6 V servo rail, not the ESP32.
```

Duplicate this block for the second arm with its own ESP32, MAC, and `ARM_ID`.

---

## 6. MAC / identity checklist

| Board | Setting | Where |
|-------|---------|--------|
| Gateway | `WHITE_ARM_MAC`, `BLACK_ARM_MAC` | `firmware/robot_ids.h` |
| White arm | `ARM_ID "WHITE"`, `GATEWAY_MAC` | `firmware/esp32_arm_receiver/` |
| Black arm | `ARM_ID "BLACK"`, `GATEWAY_MAC` | same sketch, second flash |

Each board prints its own address on the serial monitor (115200 baud) when it starts. Paste those values in (placeholder `0xFF…` / `0xAA…` will not route).

---

## 7. Signal summary (both arms)

| Function | White arm ESP32 | Black arm ESP32 |
|----------|-----------------|-----------------|
| Shoulder signal | GPIO 13 | same pin numbers on second board |
| Elbow signal | GPIO 25 | same |
| Wrist signal | GPIO 26 | same |
| E-stop | GPIO 32 | same, sharing one NC contact |
| Pickup | GPIO 33 | same |
| Magnet | GPIO 23 | same |
| Servo-rail enable | GPIO 27 | same |
| Comms | ESP-NOW ↔ gateway | ESP-NOW ↔ gateway |

---

## 8. Bring-up order (electrical)

1. Power **logic only** (gateway + one arm ESP32 on USB). Confirm the radio link with `python -m chess_robot status`.
2. Add the **12 V supply and converters** with no load; check 6 V at the converter's output.
3. Wire the **e-stop and relay before any servo**, and test them with no servos connected:
   - `python -m chess_robot status`: button out reports `DONE`; button pressed reports `emergency stop`.
   - Unplug the GPIO 32 wire: `status` must report `emergency stop`.
   - Run `python -m chess_robot home --arm white`, confirm, and check 6 V on the servo rail. Press the button: the voltage must drop.
   - Run `home` again, then disconnect GPIO 32 from the button and tie it to GND so the ESP32 sees no
     stop. Press the button: the voltage must **still** drop. Put the wire back.
4. Connect the three servos while they lie next to the arm, home them, and build them in at that angle:
   [assembly, step 6](assembly.md#6-fit-the-servos-at-the-right-angle).
5. Wire the magnet and pickup; check pickup telemetry after `magnet --state on`.
6. Repeat for second arm; set MACs; full dual-arm keep-out test.

---

## 9. Related docs

- [Parts list](parts_list.md)
- [Assembly guide](assembly.md)
- [Hardware bring-up](hardware.md)
- [Build dimensions](build_dimensions.md)
- [Architecture](architecture.md)
- [Fault recovery](fault_recovery.md)
