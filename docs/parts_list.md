# Parts list

Everything for the whole robot, starting from nothing. **Buy and build one arm first**, then run the
[precision test](hardware.md#precision-test-do-this-before-building-the-second-arm). Its result decides
two things that are still open: whether MG995 servos are precise enough, and whether 30 mm pucks can stay.

"First arm" is what you need up to that test. "Whole robot" includes it.

## Arms

| Part | First arm | Whole robot | What to look for |
|------|-----------|-------------|------------------|
| MG995 or MG996R servo, **180° version** | 3 | 6 | Metal gears, 25-tooth shaft. Some sellers' versions turn only 120°, which is too little. **Provisional until the precision test.** |
| Aluminium servo horn, round, 25T | 3 | 6 | 20 mm disc, four **threaded** M3 holes on a 14 mm circle, about 4.5 mm high in total |
| Bearing 6805-2RS (25 × 37 × 7 mm) | 4 | 8 | Elbow and wrist |
| Bearing 6808-2RS (40 × 52 × 7 mm) | 2 | 4 | Shoulder, which carries the whole arm |
| **Aluminium rod, 1/4 inch (6.35 mm), solid** | 1.4 m | 2.8 m | Cut 4 × 158 mm and 4 × 176 mm per arm. Two 36-inch rods are enough for one arm. |
| Two-part epoxy, slow (30 minutes or more) | 1 | 1 | Glues the rods into the links |
| Holding electromagnet, 12 V, 20 mm diameter, 15 mm high | 1 | 2 | About 25 N, **M3** thread in the back. Similar ones with an M4 thread or a 24 V coil do not fit this design. |
| TCRT5000 infrared sensor, bare | 1 | 2 | 10.2 × 5.8 × 7 mm, not the version on a circuit board |
| M3 heat-set insert, 4 mm hole, 6 mm long or shorter | 26 | 44 | 18 per arm and 8 for the fit gauge |
| M3 × 12 **button head** | 4 | 8 | Shoulder horn to base. Taller socket heads touch the servo. |
| M3 × 50 **countersunk** | 8 | 16 | From below through link 2 into the elbow and wrist horns |
| M3 × 10 button head | 2 | 4 | Tool head |
| M3 × 10, any head, with washer | 12 | 24 | Servos |
| M3 × 30, any head | 1 | 2 | Magnet, from above |
| M2.5 × 10 self-tapping, pan head | 12 | 24 | Bearing rings |
| M5 × 80 socket head, washer and nut each | 4 | 8 | Down through the post of the base and the baseboard |
| M5 × 35 bolt, 2 washers and nut each | 4 | 8 | Corners of the base to baseboard |
| 2.5 mm cable ties, polyimide (Kapton) tape | some | some | |

## Printed parts

Files are in [`cad/stl/`](../cad/stl). Print settings are in [assembly](assembly.md#1-print).

| File | First arm | Whole robot |
|------|-----------|-------------|
| `fit_gauge` (**print this first**) | 1 | 1 |
| `base`, `link_1`, `link_2`, `link_3`, `tool_head` | 1 each | 2 each |
| `bearing_ring`, `outer_spacer`, `inner_spacer`, `hub_cap` | 2 each | 4 each |
| `shoulder_ring`, `shoulder_outer_spacer`, `shoulder_inner_spacer`, `shoulder_cap` | 1 each | 2 each |
| `magnet_shim` (0.5 mm) | 4 | 8 |
| `puck` | 2 | 32 |
| `camera_mount` | 0 | 1 |

About 2.5 kg of PETG covers everything with spare. The longest part, link 1, is 255 × 62 mm: place it
diagonally on a 256 mm bed. A 220 mm bed is too small for it.

## Board and pieces

| Part | Whole robot | What to look for |
|------|-------------|------------------|
| Baseboard | 1 | Flat, stiff plywood or MDF, 900 × 650 × 18 mm |
| Play surface | 1 | MDF or acrylic, exactly **700 × 460 × 6 mm**, flat |
| Board print | 1 | [`cad/print/board_700x460.pdf`](../cad/print/board_700x460.pdf) at 100 %, matt vinyl or paper |
| Steel disc, 25 × 1 mm, self-adhesive | 32 | Plain steel. A magnet must stick to it. **Order after the precision test**: another puck size needs another disc. |
| Puck labels | 1 sheet | [`cad/print/puck_labels_A4.pdf`](../cad/print/puck_labels_A4.pdf) at 100 %, on thin matt sticker paper |
| Disc magnet 6 × 2 mm (optional) | 96 | Pulls pucks to the centre of a cell. See [assembly](assembly.md#8-board-and-pieces). |

## Camera

| Part | Whole robot | What to look for |
|------|-------------|------------------|
| USB webcam, 1080p | 1 | At least 60° horizontal view and a 1/4-inch tripod thread |
| 20 × 20 aluminium extrusion | 2 × 790 mm, 1 × 880 mm | |
| 20-series angle brackets with M5 screws and T-nuts | 6 | Four hold the posts to the baseboard, two hold the beam |
| M5 × 10 screw and T-nut | 2 | Camera plate to beam |
| 1/4-20 screw, 10 mm, with washer | 1 | Camera to plate |

## Electronics and power

| Part | First arm | Whole robot | What to look for |
|------|-----------|-------------|------------------|
| ESP32 DevKit (classic ESP32, not S3 or C3) | 2 | 3 | One gateway and one per arm |
| 12 V desktop supply, **at least 10 A**, 150 W class | 1 | 1 | Closed housing, approved for your country, with a cord. No mains wiring needed. |
| 12 V to 6 V step-down converter, **at least 10 A** | 1 | 2 | One per arm, for example Pololu D42V110F6 (6 V, 11 A typical) |
| 12 V to 5 V step-down converter, 2 A | 1 | 1 | Feeds the arm ESP32s |
| 12 V automotive relay with socket, 30 A DC contacts | 1 | 2 | Switches servo power |
| Emergency stop button, latching, **2 normally closed contacts**, in a box | 1 | 1 | |
| Blade fuse holder with 10 A fuse | 1 | 2 | Servo power, one per arm |
| Blade fuse holder with 15 A fuse | 1 | 1 | Right after the 12 V supply |
| MOSFET IRLZ44N (the **L** matters) | 2 | 4 | Relay coil and magnet |
| Diode 1N4007 | 2 | 4 | Across the relay coil and the magnet |
| Electrolytic capacitor 1000 µF, 16 V or more | 1 | 2 | Servo rail, after the relay |
| Capacitor 100 nF | 1 | 2 | Emergency stop input |
| Resistors: 220 Ω / 470 Ω / 4.7 kΩ / 10 kΩ | 3 / 1 / 1 / 2 | 6 / 2 / 2 / 4 | |
| Trimmer 10 kΩ | 1 | 2 | Sensor sensitivity |
| Perfboard, screw terminals, 3-pin servo extension leads | 1 set | 2 sets | |
| Wire 1.5 mm² / 0.75–1 mm² (18 AWG) / 0.25–0.34 mm² (22 AWG) | some | some | Main 12 V and ground / 6 V rail / servos, magnet, signals. Use fine-stranded wire where it bends. |
| USB cable, data type | 1 | 1 | Gateway to PC |

## Tools

3D printer, soldering iron (also for the heat-set inserts), caliper, multimeter, drill with 5.5 mm and 3.2 mm bits,
hacksaw and file, hex keys, wire stripper, and a Windows, macOS or Linux PC.

## Where the sizes come from

Bought parts differ between makers, and the servo ears and shaft are not confirmed by a maker's drawing.
Sizes that need checking are marked `MEASURE` in [`cad/dimensions.py`](../cad/dimensions.py), and the fit gauge tests
them in one print. Sources: [MG995](https://components101.com/motors/mg995-servo-motor),
[D42V110F6 regulator](https://www.pololu.com/product/5673).
