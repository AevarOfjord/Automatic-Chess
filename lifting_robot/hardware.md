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
| Round rocker switch with a light, rated **12 V DC, 16 A or more**, for a 20.2 mm hole | 1 | Cuts all servo power. For example [SparkFun COM-11155](https://www.sparkfun.com/rocker-switch-round-w-blue-led.html), $1.75, or [Lawson DY41120043](https://www.lawsonproducts.com/products/rocker-switch-spst-14v-dc-20a-28v-dc-10a-red-led-round-on-off-dy41120043), 20 A at 14 V DC. A rating for 125 or 250 V AC only is not enough. Up to 40 mm deep with its plugs |
| Lit push button, 16 mm, momentary: blue, green, yellow, white, red | 1 each | [Adafruit 1477](https://www.adafruit.com/product/1477), 1440, 1441, [1479](https://www.adafruit.com/products/1479), 1439, about $2 each. Not the latching ones |
| Raspberry Pi Pico H, with its pins soldered on | 1 | Reads the buttons and drives their lights. [About $5](https://www.adafruit.com/product/5525) |
| Resistor, 220 ohm, 1/4 W | 5 | One for each button's light |
| Jumper lead with a female end, 200 mm | 11 | From the Pico to the buttons |
| Micro-USB data lead, to the computer | 1 | For the Pico. Charging-only leads don't work |
| 12 V, 6 A power supply with a 5.5 x 2.1 mm plug | 1 | |
| Panel socket, 5.5 x 2.1 mm | 1 | For an 8 mm hole |
| Inline fuse holder with a 7.5 A blade fuse | 1 | Up to 36 x 14 x 14 mm |
| Lever connector, 5-way | 2 | Wago 221-415 or alike |
| USB-C lead, to the computer | 2 | |
| Red and black stranded wire, 1 mm² | 2 m each | 12 V and 6 V power |
| Insulated blade connector | 3 | To fit the switch's blades, often 4.8 mm |
| 3-core servo cable, 0.5 mm² | 8 m | All four servo lines. Each core up to 1.9 mm thick |

How it all connects is in [the wiring guide](wiring.md).

## Moving parts

| Part | Count | Notes |
|------|-------|-------|
| Bearing 6805-2RS, 25 x 37 x 7 mm | 8 | |
| Neodymium disc magnet, 6 x 2 mm, N42 | 130 | One in each of the 34 pieces, 64 squares and 32 tray slots. A pack of 150 was [$18.29](https://totalelement.com/products/6mm-x-2mm-neodymium-rare-earth-permanent-disc-magnets-n42-150-pack) in December 2026. Dangerous if swallowed |

The lift's rail and carriage are printed. If they don't slide well in [the first test](assembly.md#test-the-lift-slide), buy two 100 mm MGN9 rails with MGN9C carriages instead, about $10 to $20 each, plus eight M3 x 8 socket screws. They fit the same holes, so nothing else needs printing again. The printed slide has some play, estimated at up to 0.5 mm at the fingertips. Keep a bought carriage on its rail, or its balls fall out.

## Screws

| Part | Count | Where |
|------|-------|-------|
| M3 x 8 **countersunk** (ISO 10642) | 26 | 11 per arm, 4 in the console lid |
| M3 x 8 socket | 8 | Elbow caps |
| M3 x 10 socket | 10 | Rails |
| M3 x 12 socket | 24 | 16 for the big servos' horns, 8 for the lift carriages |
| M4 x 16 socket | 2 | Axle of each arm's second finger |
| M4 x 20 socket | 8 | Arm to hub |
| M5 x 35 socket, with nut and washers | 8 | Columns to the base |
| M2 x 8 self-tapping | 8 | Big servos |
| M3 x 6 and M2 x 4 | 4 each | The middle screws of the servos' horns. Usually packed with the servos, so check before you order |
| 4 x 16 mm countersunk wood screw | 11 | 8 in the board, 3 in the console |

## Base and supplies

| Part | Count |
|------|-------|
| 18 mm birch plywood, 480 x 610 mm or larger | 1 |
| Screw-on rubber foot, 25 mm wide, 12 mm high, with its screw | 5 |
| 8 mm spiral cable wrap | about 1 m |
| 5 mm spiral cable wrap, for the grip servos' loops | about 0.5 m |
| 3 mm heat-shrink tube, for the solder joints | about 0.3 m |
| PETG filament in six colors: ivory, red, brass, dark brown, cream, dark green | about 3.4 kg in all, plus supports |
| Dark green paint or stain, and clear varnish | |
| Two-part epoxy, solder, adhesive cable clips, double-sided tape, light grease | |

## Sizes the design uses

If your part differs, change the design before you print. **Estimates** are not in any maker's figures that we found, so measure those first.

| Part | From the maker | Estimates |
|------|----------------|-----------|
| ST3215 | Case 45.22 x 24.72 x 35 mm, shaft 10.11 mm from the end, horn 19.95 mm across ([Waveshare](https://docs.waveshare.com/ST3215_Servo)) | Horn's face 1.1 mm above the case, place of the two sockets, depth of the screw holes |
| SC09 | Case 23.2 x 12.1 x 25.25 mm, shaft 3.95 mm across, M2 x 4 screw ([Feetech](https://files.seeedstudio.com/products/Feetech/SCS0009-Specifications.pdf), [Waveshare](https://www.waveshare.com/wiki/SC09_Servo)) | Ears 32.2 mm wide in all, place of the shaft, size of the horn, where the lead comes out |
| MGN9 rail and MGN9C carriage, only if you buy them | Every size, from [HIWIN's catalog](https://s3.amazonaws.com/www.motionusa.com/hiwin/2025/MG%20Series-2025.pdf). Other makers may differ a little | |
| 6805-2RS bearing | 25 x 37 x 7 mm | |
| Servo plug, Molex 5264, 3 pins | 9.9 x 3.9 mm ([RS](https://uk.rs-online.com/web/p/wire-housings-plugs/7979105)) | Stands 6 mm out of the socket |
| Rocker switch and push buttons | Holes of 20.2 mm and 16 mm | How deep they are, and where their pins sit |
| Cables | | Every path and length. Real cable is stiffer than drawn |

Each arm has 57 screws, nuts and washers, 22 printed parts, 3 plugs and 3 solder joints.
