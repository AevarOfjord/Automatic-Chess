# Hardware for the lifting robot

Everything to buy for both arms, the board and the console. Printed parts are in the [README](README.md#print-it).

Before you order everything, buy one ST3215 and one SC09 and [try them in the prints](assembly.md#check-one-servo-against-the-prints).
A rough total is about $370 including filament. Prices were not checked shop by shop.

## Motors and electronics

| Part | Count | Notes |
|------|-------|-------|
| Waveshare ST3215 bus servo, **12 V version** | 4 | Shoulder and elbow of each arm |
| Waveshare SC09 bus servo, 6 V, 2.3 kg cm | 4 | Lift and grip of each arm. **Never connect these to 12 V.** Uses its round white horn |
| Waveshare Bus Servo Adapter (A), 42 x 33 mm | 2 | One for the 12 V servos, one for the 6 V servos. Jumper on **B** for USB. Its maker lists 9 to 12.6 V input, so check that it works at 6 V with the first SC09 |
| 12 V to 6 V step-down converter, 5 A | 1 | Set to 6.0 V with a multimeter before connecting it |
| 12 V automotive relay, 30 A, with socket | 1 | Cuts all servo power |
| 22 mm latching mushroom stop button, **normally closed** | 1 | In the relay's coil line |
| 12 V indicator lamp, 6 mm hole | 1 | |
| 12 V, 6 A power supply with a 5.5 x 2.1 mm plug | 1 | |
| Panel socket, 5.5 x 2.1 mm | 1 | For an 8 mm hole |
| Inline fuse holder with a 7.5 A blade fuse | 1 | Up to 36 x 14 x 14 mm |
| Lever connector, 3-way | 1 | Wago 221-413 or alike |
| Lever connector, 5-way | 2 | Wago 221-415 or alike |
| USB-C lead, to the computer | 2 | |
| Red and black stranded wire, 1 mm² | 2 m each | 12 V and 6 V power |
| Yellow stranded wire, 0.5 mm² | 2 m | Stop button, relay coil and lamp |
| 6.3 mm insulated blade connector | 4 | Not needed if the relay's socket has leads |
| 3-core servo cable, 0.5 mm² | 8 m | All four servo lines |

How it all connects is in [the wiring guide](wiring.md).

## Moving parts

| Part | Count | Notes |
|------|-------|-------|
| Bearing 6805-2RS, 25 x 37 x 7 mm | 8 | |
| MGN9 linear rail, 100 mm | 2 | |
| MGN9C carriage | 2 | Keep it on the rail, or its balls fall out |

## Screws

| Part | Count | Where |
|------|-------|-------|
| M3 x 8 **countersunk** (ISO 10642) | 32 | 14 per arm, 4 in the console lid |
| M3 x 8 socket | 8 | Rail carriages |
| M3 x 10 socket | 10 | Rails |
| M3 x 12 socket | 16 | Big servos' horns |
| M4 x 16 socket | 2 | Axle of each arm's second finger |
| M4 x 20 socket | 8 | Arm to hub |
| M5 x 35 socket, with nut and washers | 8 | Columns to the base |
| M2 x 6 self-tapping | 8 | Big servos |
| 4 x 16 mm countersunk wood screw | 11 | 8 in the board, 3 in the console |

## Base and supplies

| Part | Count |
|------|-------|
| 18 mm birch plywood, 480 x 610 mm or larger | 1 |
| Screw-on rubber foot, 25 mm wide, 12 mm high, with its screw | 5 |
| 8 mm spiral cable wrap | about 1 m |
| PETG filament in six colors: ivory, red, brass, dark brown, cream, dark green | about 3 kg in all |
| Dark green paint or stain, and clear varnish | |
| Two-part epoxy, heat-shrink tube, solder, adhesive cable clips, double-sided tape, light grease | |
