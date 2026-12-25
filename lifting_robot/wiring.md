# Wiring the lifting robot

Every connection inside the console, in the order to make them. It is for this design, **not** the sliding robot in [`docs/wiring.md`](../docs/wiring.md).

**Nobody has built this yet.** Have someone who knows electronics check your wiring before first power.  
Keep the power supply out of the wall until a step says otherwise.  
Terminals on your boards may sit elsewhere than you expect. Go by the words printed on them.

## The circuit

```mermaid
flowchart LR
    S["12 V socket"] -->|"+"| F["7.5 A fuse"] --> L["3-way connector<br>always live"]
    L -->|"30"| R["Relay contacts"] -->|"87"| M["Red 5-way connector<br>dead after a stop"]
    L --> B["Stop button<br>NC contacts"] -->|"85"| K["Relay coil"]
    M --> A1["12 V adapter"] --> G["4 big servos"]
    M --> C["Converter<br>set to 6.0 V"] --> A2["6 V adapter"] --> P["4 small servos"]
    M --> I["Lamp"]
    A1 & A2 -.->|"USB-C"| PC["Computer"]
```

Every minus meets in one black 5-way connector: the socket, the relay coil's 86, the lamp, the 12 V adapter and the converter's input.

| Wire | Used for |
|------|----------|
| Red, 1 mm² | 12 V |
| Black, 1 mm² | Minus |
| Red with orange tape at both ends, 1 mm² | 6 V, for the small servos only. Called orange below |
| Yellow, 0.5 mm² | Stop button, relay coil and lamp |

## Steps

### 1. Set out the open console

Two servo adapters, the converter, the relay, the fuse holder and three lever connectors, held with double-sided tape.  
The power socket goes in the back panel.

### 2. Fit the button and lamp in the lid

Both clamp in with their own nuts.  
Keep the lid beside the console, and give its wires 200 mm to spare, so that it can open later.

### 3. Set the converter to 6.0 volts

Do this before anything joins its output.  
Feed 12 V to its IN + and IN - only, and measure OUT with the multimeter.  
Turn its little screw until it reads 6.0 V. Then unplug it and take the 12 V off again.

### 4. Socket to fuse to 3-way connector

Red, 1 mm²: socket's center contact to one side of the fuse holder.  
Red: other side of the fuse to the 3-way connector.  
This is the only 12 V that stays on after a stop.

### 5. Socket minus to the black connector

Black, 1 mm²: socket's outer contact to the first 5-way connector.  
Mark it with black tape. Every minus meets here.

### 6. Run the power through the relay

Red: 3-way connector to relay 30.  
Red: relay 87 to the second 5-way connector. Mark that one with red tape.  
If your relay has an 87a, leave it empty and cover it.

### 7. Wire the stop button to the coil

Yellow, 0.5 mm²: 3-way connector to one contact of the stop button's NC pair, often marked 1 and 2.  
Yellow: its other NC contact to relay 85.  
Black: relay 86 to the black connector.  
Pressing stop, or a broken wire here, cuts the power.

### 8. Connect the lamp

Yellow: red-taped connector to the lamp's +.  
Black: lamp's - to the black connector.  
It is lit only while the motors have power.

### 9. Power the 12 volt adapter

This is the one for the four big servos. Label it 12 V.  
Red: red-taped connector to + on its green terminal.  
Black: black connector to -.

### 10. Power the 6 volt adapter

Label it 6 V. Its small servos must never get 12 V.  
Red: red-taped connector to converter IN +. Black: black connector to IN -.  
Orange: OUT + to the second adapter's +. Black: OUT - to its -.

### 11. Check it with the power off

Pull every wire gently.  
With the multimeter on beep: no beep between the red-taped and black connectors, or between + and - on either adapter.  
Across the stop button's two contacts: a beep when released, none when pressed.

### 12. First power, with no servos

Plug in the supply. The relay clicks and the lamp lights.  
Measure 12 V on the first adapter, and 6.0 V on the second, with + and - the right way round.  
Press stop: the lamp goes out and both adapters fall to 0 V.  
If anything differs, unplug it and stop here.

### 13. Make the four servo lines

Unplug the supply.  
Cut a servo lead in half and solder 3-core cable between the halves. Cover each joint with heat-shrink.  
Join each pin to the same pin at the other end. Check with the multimeter, and don't trust the colors.  
Big line: shoulder, then elbow. Small line: lift, then grip. Label both ends of each.

### 14. Plug in the ivory arm's lines

The lines run under the base board from the hole below the arm.  
Big line to the 12 V adapter. Small line to the 6 V adapter.  
Match each pin of the plug to the letters printed on the board.  
If a board has only one free socket, chain the arms' lines together.

### 15. Plug in the red arm's lines

The same again, through the other opening.  
Hold the cables to the board with adhesive clips, clear of the feet.

### 16. Connect the computer

On each adapter, move the little jumper cap to B, for USB.  
One USB-C lead from each goes out of the back slot to the computer.

### 17. Test one arm, then stop it

Keep hands clear. Every servo needs [its own number](assembly.md#number-the-servos-and-center-them) first.  
Plug in, then run `python -m lifting_robot servo list`. It should find servos 1 to 4 on each adapter.  
Press stop: both arms must go limp.  
The supply gives 6 A and one jammed big servo can take 2.7 A, so [the program](software.md) holds the big ones to half of their force.

### 18. Close the lid

Fold the wires in, away from the relay and converter.  
Four M3 x 8 screws.

## Where this comes from

The adapter's jumper, power input and USB port, and the servos' voltages and currents, are from Waveshare's pages:
[adapter](https://docs.waveshare.com/Bus_Servo_Adapter_A/Product-Wiring-Example),
[ST3215](https://waveshare.com/wiki/ST3215_Servo) and [SC09](https://waveshare.com/wiki/SC09_Servo).
They don't say how many servo ports the adapter has or how its pins are ordered, so check yours.
