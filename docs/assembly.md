# Assembly guide

![The whole robot](../Images/cad_assembly.png)

> **Not built yet.** The parts were checked against each other in CAD and against the motion software, but
> nobody has printed them. Print the fit gauge first, build one arm, and run the
> [precision test](hardware.md#precision-test-do-this-before-building-the-second-arm) before you buy the rest.

You need the [parts list](parts_list.md) and the [wiring diagram](wiring.md). The editable model is
[`cad/step/assembly.step`](../cad/step/assembly.step); it opens in Fusion and most other CAD programs.

Heights are measured from the top of the play surface.

## 1. Print

Print **`fit_gauge` first** and test your bought parts in it:

| Test | It should | If not, change in `cad/dimensions.py` |
|------|-----------|----------------------------------------|
| Servo in the pocket, shaft down | drop in, its four holes over the printed ones | the `SERVO_…` sizes |
| Bearing in the round hole, from below | push in by hand, without rattling | `BEARING_BORE` |
| Bearing over the round boss | slide on by hand, without rattling | `BEARING_BOSS` |
| Horn on the boss | holes line up | `HORN_CIRCLE` |
| 1/4 inch rod in the small block | push through by hand, with a little room for glue | `ROD_HOLE` |

Also measure the total height of the horn (`HORN_H`) and the distance from the servo's ears to the tip of its
shaft (`SERVO_FLANGE_TO_TIP`). After a change, rebuild all files:

```
pip install -r cad/requirements.txt
python cad/build_parts.py
python cad/check_fit.py
```

`check_fit.py` must end with "No part touches another".

Then print the parts for one arm. The STL files already lie the right way up.

| Parts | Walls | Infill | Supports |
|-------|-------|--------|----------|
| `base`, `link_1`, `link_2` | 5 | **100 %** | none |
| `link_3` | 4 | 15 % | none |
| `tool_head` and small parts | 4 | 100 % | none |
| `puck` | 3 | 100 % | none |

Use 0.2 mm layers, in PETG. PLA slowly bends under a constant load and softens near the warm servos.
Do not save plastic on the base, link 1 and link 2: the arm would [sag onto the pieces](#why-the-links-have-rods).

Press the M3 inserts in with a soldering iron, flush or slightly below the surface: 4 in the hub of the base,
4 around each servo pocket, and 2 under the tip of link 3.

### Glue in the aluminium rods

Do this before any bearing goes in. The rods carry the arm; the plastic only holds them in place.

1. Saw the 1/4 inch rod: 4 pieces of **158 mm** for link 1 and 4 of **176 mm** for link 2. File the ends smooth.
2. Roughen them with sandpaper, wipe them with alcohol, and try them dry.
3. **Link 1:** the rods go in through the four holes in the back of the large shoulder housing. Coat a rod with epoxy,
   push it in with a turning motion, and push on with a spare piece until it stops. No rod may stick out into the
   round bearing hole. Wipe off all glue there.
4. **Link 2:** the four holes run from end to end. The rods end just inside both rounded ends.
5. Lay both links on a flat surface until the epoxy is hard. A link that sets crooked stays crooked.

## 2. How a joint is built

![A joint cut open](../Images/cad_joint_section.png)

The three joints work the same way. The shoulder uses the larger bearings and the parts whose names start with
`shoulder_`. Two bearings (light grey) carry the arm, so the servo only turns it.
The **hub** (dark) belongs to the lower part: the base, or link 2. The **housing** (white) belongs to link 1 or 3.
The horn is screwed to the hub, and the servo sits on top with its shaft down into the horn.

| Joint | Hub on | Housing and servo on |
|-------|--------|----------------------|
| Shoulder | base | link 1 |
| Elbow | link 2, one end | link 1, other end |
| Wrist | link 2, other end | link 3 |

Build one joint like this:

1. Turn the housing upside down. Drop the `hub_cap` in, all the way to the bottom.
   **It cannot be added after the bearings.**
2. Press in the first bearing until it stops. Push only on its outer ring.
3. Put in the `outer_spacer`, and the `inner_spacer` inside it.
4. Press in the second bearing.
5. Screw on the `bearing_ring` with four M2.5 screws. It holds the bearings in.
6. Turn the housing the right way up and push it down onto the hub until the bearing rests on the hub's shoulder.
7. Put the horn on the cap, through the servo pocket, and line up the holes. Tighten the screws crosswise. The cap pulls
   both bearings tight. Use a little threadlocker that is safe for your plastic.
   - **Elbow and wrist:** four M3 × 50 countersunk screws from below, through link 2, into the threads of the horn.
     Their tips may stand out at most 1.5 mm above the horn, or they touch the servo.
   - **Shoulder:** four M3 × 12 **button head** screws from above into the inserts of the base. First drill the threads
     out of this one horn with a 3.2 mm bit, so the screws can pull it down.
8. Turn the joint by hand. It must move freely with no wobble. If it is stiff, loosen the four screws slightly.

**Do not fit the servo yet.** Its angle has to be set first, in [step 6](#6-fit-the-servos-at-the-right-angle).
The screw in the middle of the horn is not used.

## 3. Put one arm together

![One arm](../Images/cad_arm.png)

0. Bolt the base to the baseboard first ([step 5](#5-baseboard), points 1 and 2). Its four long bolts are under the
   `shoulder_cap` and cannot be reached later.
1. Join link 1 to the **base** (shoulder).
2. Join the other end of link 1 to **link 2** (elbow). Both ends of link 2 are the same.
3. Join **link 3** to the free end of link 2 (wrist).

Link 2 runs below links 1 and 3. Check with a ruler, from joint centre to joint centre:
200, 160, and 180 mm to the hole for the magnet.

## 4. Magnet and pickup sensor

![Tool head from below](../Images/cad_tool_head.png)

1. Solder four thin wires to the TCRT5000, insulate them, and push it up into the pocket of the `tool_head`
   with its two lenses facing down, level with the lower edge. Fix it with a drop of hot glue.
2. Screw the `tool_head` under the tip of link 3 with two M3 × 10 button heads. The sensor points back to the wrist.
3. Put two `magnet_shim` discs on the magnet and fasten it from above, through link 3, with the M3 × 30 screw.
   Do not force it: the thread is only about 6 mm deep.
4. Stick one layer of Kapton tape on the magnet's face. It helps the puck let go.
5. Lead all wires up through the hole behind the tip.

## 5. Baseboard

Mark the centre of the baseboard and both centre lines. All positions are from that centre, in mm.
White's side is −y.

| What | x | y |
|------|---|---|
| Play surface, 700 × 460 | −350 to +350 | −230 to +230 |
| White base, four 5.5 mm holes | ±43 | −239.5 and −275.5 |
| Black base, four 5.5 mm holes | ±43 | +239.5 and +275.5 |
| White base, four 5.5 mm holes under the post | 0 / ±13.5 | −255 ± 13.5 / −255 |
| Black base, the same | 0 / ±13.5 | +255 ± 13.5 / +255 |
| Shoulder axes (check) | 0 | −255 and +255 |
| Camera posts (centres) | ±430 | 0 |

1. Fix the play surface with double-sided tape, or with flush countersunk screws in the outer 20 mm.
2. Set each base against the long edge of the play surface, with the notch at x = 0, and bolt it down: four
   M5 × 80 down through the post, with washers and nuts under the baseboard, and four M5 × 35 at the corners.
   Tighten the long ones firmly but without crushing the plastic, and again after a day. Give the baseboard feet that
   are at least 15 mm high, so that the nuts stay clear of the table.
3. Swing the arm over the whole surface by hand. The magnet must stay **5.3 mm** above it, which is
   **1.2 mm above a puck**, everywhere. Use a puck and a 1.2 mm feeler gauge or stacked cards.
   - The arm hangs lower the further it reaches, by about half a millimetre. Set the gap in the middle of the board, then
     check the far corners and the squares next to the base. Between 0.6 and 1.8 mm is fine. **Less than 0.6 mm
     anywhere is not.**
   - Too high or low everywhere: add or remove a `magnet_shim` (0.5 mm each).
   - Different from side to side: put paper or thin washers under the base.

The arms reach beyond the bases. Keep an area of about **900 × 830 mm** free of cables, cups and hands, and
do not put walls on the baseboard inside it.

## 6. Fit the servos at the right angle

First finish the electrics up to and including the emergency stop test in [wiring, section 8](wiring.md#8-bring-up-order-electrical).
Then, with **no servo in the arm**:

1. Lay the three servos next to the arm and connect them. Label them J1 shoulder, J2 elbow, J3 wrist.
2. Run `python -m chess_robot home --port COMx --arm white`. The servo shafts turn to the angles of the rest pose.
3. Press the emergency stop and unplug the servos. **Do not turn their shafts.**
4. Put the arm in its rest pose: links 1 and 2 in one straight line along the outside of the long table edge,
   White's towards +x and Black's towards −x, and link 3 bent 90° along the short edge, over the table side.
5. Lower each servo into its pocket, shaft down. The body points along the link it sits in.
   The teeth will usually not line up exactly, so the link has to turn a little.
6. If it is more than about 2° off, lift the servo out and turn the horn on its cap by one, two or three holes.
   Each horn position shifts the teeth by 3.6°, so one of the four is always within 1.8°. For the elbow and wrist, first
   turn the arm outwards until link 2 is past the edge of the table, to reach its screws from below.
7. Screw the servo down with four M3 × 10 screws and washers.
8. The rest is corrected in software: change `midUs` in `jointCal` in the arm sketch, by about 11 for each degree.
   The precision test later gives you the exact numbers.

Now home the arm again and check that each joint turns the right way:

| Command (`--arm white`, `--single-arm`) | Seen from above, this link turns counter-clockwise |
|-----------------------------------------|-----------------------------------------------------|
| `jog --joint shoulder --deg 5` | link 1 |
| `jog --joint elbow --deg 5` | link 2 |
| `jog --joint wrist --deg 5` | link 3 |

If one turns the other way, your servo is built in reverse. Change that joint's `dir` in `jointCal`, flash, take
the servo out, and set it again from the start of this step. The elbow is already `-1`, because its servo body sits
on link 1 and its shaft drives link 2.

## 7. Cables

- Tie the cables to the slots on top of links 1 and 3, and tape them along link 2.
- Leave a loose loop at every joint. The elbow and wrist turn 180° and the shoulder turns 180° in total.
- Move the arm by hand through its whole range. No cable may pull tight, drop below link 2, or touch a puck.
- Put the electronics outside the free area from step 5, for example under the baseboard.

## 8. Board and pieces

1. Print [`board_700x460.pdf`](../cad/print/board_700x460.pdf) at 100 % (a print shop can do it) and check that it is 700 × 460 mm.
   Tape it to the play surface with **a1 at the left end of White's side**. Do not glue it yet.
2. Make two pucks: stick a steel disc in the recess and a [label](../cad/print/puck_labels_A4.pdf) on top. The steel and the label are on
   the upper side, facing the magnet. The white rim is what the sensor sees, so keep it clean and matt.
3. Set the sensor's trimmer as described in [wiring](wiring.md#pickup-sensor).
4. Test `magnet --state on` and a `transfer` with one puck. It must slide without falling behind and stay when released.
5. Run the precision test. **Only then** make the other 30 pucks and the second arm.
6. Optional: if pucks do not settle in the middle of their cells, drill 6.2 mm holes, 2.1 mm deep, at the printed crosses,
   glue a 6 × 2 mm magnet flush in each, all the same way up, and test one first: the arm must still pull a puck away.
7. Glue the board print down.

## 9. Camera

1. Fix the two 790 mm posts to the baseboard at x = ±430, y = 0, and the 880 mm beam on top of them.
2. Screw `camera_mount` under the middle of the beam and the camera under the plate, looking straight down, about 750 mm
   above the board.
3. The picture must show the whole 700 × 460 mm surface, with the arms at rest. Light it evenly and avoid reflections.
4. Continue with [calibration](hardware.md#camera).

## Why the links have rods

The magnet passes only 1.2 mm above the pieces, at the end of a 540 mm arm. Without rods, a calculation gives about
0.6 to 6 mm of sag, depending on how far the arm reaches. With the rods, the larger shoulder bearings, the bolts through
the base and solid prints it is 0.1 to 0.6 mm, and the difference between near and far squares stays near 1.1 mm
even if the plastic loses half its stiffness over months, with a little play in the bearings. These are calculated values. Nobody has measured
a real arm yet, so do the gap check in [step 5](#5-baseboard) and repeat it after a week.

## 10. Second arm and first game

Build the second arm the same way, with `ARM_ID "BLACK"` in its sketch and its own `jointCal`. It stands on
the far side, turned by 180°. Then follow the [safe first motion sequence](hardware.md#safe-first-motion-sequence) from start to end.
