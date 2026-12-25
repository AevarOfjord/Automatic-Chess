# Wiring the lifting robot

Every connection inside the console, in the order to make them. It is for this design, **not** the sliding robot in [`docs/wiring.md`](../docs/wiring.md).

**Nobody has built this yet.** Have someone who knows electronics check your wiring before first power.  
Keep the power supply out of the wall until a step says otherwise.  
Terminals on your boards may sit elsewhere than you expect. Go by the words printed on them.

## The circuit

```mermaid
flowchart LR
    S["12 V socket"] -->|"+"| F["7.5 A fuse"] --> W["Power switch<br>with its own light"]
    W --> M["Red 5-way connector<br>dead when switched off"]
    M --> A1["12 V adapter"] --> G["4 big servos"]
    M --> C["Converter<br>set to 6.0 V"] --> A2["6 V adapter"] --> P["4 small servos"]
    A1 & A2 -.->|"USB-C"| PC["Computer"]
    B["5 buttons<br>and their lights"] --- N["Button board<br>Raspberry Pi Pico"] -.->|"micro-USB"| PC
```

Every minus meets in one black 5-way connector: the socket, the switch's light, the 12 V adapter and the converter's input.  
The button board gets its power from the computer. **No wire joins it to the 12 V side.**

| Wire | Used for |
|------|----------|
| Red, 1 mm² | 12 V |
| Black, 1 mm² | Minus |
| Red with orange tape at both ends, 1 mm² | 6 V, for the small servos only. Called orange below |
| Jumper leads, any color | Buttons and their lights. Label each one |

## Steps

### 1. Set out the open console

Two servo adapters, the converter, the button board with its pins up, the fuse holder and two lever connectors, held with double-sided tape.  
The power socket goes in the back panel.

### 2. Fit the switch and buttons in the lid

The switch snaps in, with its on side toward the back. The buttons clamp in with their own nuts: from the back blue, green, yellow, white, red.  
Keep the lid beside the console, and give its wires 200 mm to spare, so that it can open later.

### 3. Set the converter to 6.0 volts

Do this before anything joins its output.  
Feed 12 V to its IN + and IN - only, and measure OUT with the multimeter.  
Turn its little screw until it reads 6.0 V. Then unplug it and take the 12 V off again.

### 4. Socket to fuse to switch

Red, 1 mm²: socket's center contact to one side of the fuse holder.  
Red: other side of the fuse to the switch's supply blade.  
These two wires keep 12 V when the switch is off, so unplug the supply before you work inside.

### 5. Socket minus to the black connector

Black, 1 mm²: socket's outer contact to the first 5-way connector.  
Mark it with black tape. Every minus meets here.

### 6. Switch to the red connector

Red, 1 mm²: the switch's load blade to the second 5-way connector. Mark that one with red tape. Everything on it is dead when the switch is off.  
Black: the switch's ground blade to the black connector, for its light.  
The blades' order differs between switches, so go by the drawing that came with yours.

### 7. Power the 12 volt adapter

This is the one for the four big servos. Label it 12 V.  
Red: red-taped connector to + on its green terminal.  
Black: black connector to -.

### 8. Power the 6 volt adapter

Label it 6 V. Its small servos must never get 12 V.  
Red: red-taped connector to converter IN +. Black: black connector to IN -.  
Orange: OUT + to the second adapter's +. Black: OUT - to its -.

### 9. Join the buttons' grounds

On every button, one switch pin and the light's - pin go to ground.  
Run one thin black wire from pin to pin past all five buttons, and from there to the button board's pin 3, marked GND.  
This is the button board's own ground. It does not go to the black connector.

### 10. Wire the five buttons

Solder a jumper lead to each button's other switch pin, and push its plug on the button board.  
SET UP to GP2, START to GP3, PAUSE to GP4, RESET to GP5, RELEASE to GP6.  
With its pins up, the names are printed beside them.

### 11. Wire the five lights

Solder a 220 ohm resistor to each light's + pin, then a jumper lead to the resistor. Cover both joints with heat-shrink.  
SET UP to GP10, START to GP11, PAUSE to GP12, RESET to GP13, RELEASE to GP14.  
These pins carry 3.3 V. Never let 12 V touch this board: it would also reach the computer.

| Button | Color | Its switch | Its light, through 220 ohm |
|--------|-------|------------|-----------------------------|
| SET UP | Blue | GP2, pin 4 | GP10, pin 14 |
| START | Green | GP3, pin 5 | GP11, pin 15 |
| PAUSE | Yellow | GP4, pin 6 | GP12, pin 16 |
| RESET | White | GP5, pin 7 | GP13, pin 17 |
| RELEASE | Red | GP6, pin 9 | GP14, pin 19 |

### 12. Check it with the power off

Pull every wire gently.  
With the multimeter on beep: no beep between the red-taped and black connectors, between + and - on either adapter, or between the button board's GND and anything red.  
Across the switch's supply and load blades: a beep when on, none when off.

### 13. First power, with no servos

Leave the USB leads off. Switch off, then plug in the supply. Nothing should light.  
Switch on: the switch lights.  
Measure 12 V on the first adapter, and 6.0 V on the second, with + and - the right way round.  
Switch off: its light goes out and both adapters fall to 0 V.  
If anything differs, unplug it and stop here.

### 14. Make the four servo lines

Unplug the supply.  
Cut a servo lead in half and solder 3-core cable between the halves. Cover each joint with heat-shrink.  
Join each pin to the same pin at the other end. Check with the multimeter, and don't trust the colors.  
Big line: shoulder, then elbow. Small line: lift, then grip. Label both ends of each.

### 15. Plug in the ivory arm's lines

The lines run under the base board from the hole below the arm.  
Big line to the 12 V adapter. Small line to the 6 V adapter.  
Match each pin of the plug to the letters printed on the board.  
If a board has only one free socket, chain the arms' lines together.

### 16. Plug in the red arm's lines

The same again, through the other opening.  
Hold the cables to the board with adhesive clips, clear of the feet.

### 17. Connect the computer

On each adapter, move the little jumper cap to B, for USB.  
One USB-C lead from each goes out of the back slot to the computer, and so does the button board's micro-USB lead.  
If the computer has too few ports, use a small USB hub.  
Then run `python -m lifting_robot panel`. It lights one button after the other, and you press each.

### 18. Test one arm, then switch it off

Keep hands clear. Every servo needs [its own number](assembly.md#number-the-servos-and-center-them) first.  
Switch on, then run `python -m lifting_robot servo list`. It should find servos 1 to 4 on each adapter.  
Switch off: both arms must go limp.  
The supply gives 6 A and one jammed big servo can take 2.7 A, so [the program](software.md) holds the big ones to half of their force.

### 19. Close the lid

Fold the wires in, away from the converter.  
Four M3 x 8 screws.

## Where this comes from

The adapter's jumper, power input and USB port, and the servos' voltages and currents, are from Waveshare's pages:
[adapter](https://docs.waveshare.com/Bus_Servo_Adapter_A/Product-Wiring-Example),
[ST3215](https://waveshare.com/wiki/ST3215_Servo) and [SC09](https://waveshare.com/wiki/SC09_Servo).
They don't say how many servo ports the adapter has or how its pins are ordered, so check yours.
The buttons' lights need about 2 to 3 V and a resistor of 220 to 1000 ohm ([Adafruit](https://www.adafruit.com/product/1477)). From the Pico's 3.3 V the blue and white ones may be a little dim.
