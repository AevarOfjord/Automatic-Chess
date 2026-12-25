# Building the lifting robot

For the design in this folder, **not** the sliding robot in [`docs/assembly.md`](../docs/assembly.md).  
Nobody has built this yet. Expect to correct a size or two, and test-fit the first arm before you print the second.

Mains and motor power: have someone who knows electronics check the wiring before you first plug it in.

## Tools

- 3D printer with a bed of at least 220 x 220 mm
- Saw, or a store that cuts plywood
- Drill with 2.5, 4, 5.5, 8 and 16 mm bits
- Hex keys: 2, 2.5, 3 and 4 mm
- Small Phillips screwdriver
- 8 mm wrench
- Wire stripper, and a crimp tool for blade connectors
- Soldering iron
- Multimeter

## Before you start

### Test the lift slide

Print [`print/00_lift_slide_test.3mf`](print/00_lift_slide_test.3mf): one rail, and three carriages marked with one, two and three dots. Their gaps are 0.10, 0.15 and 0.20 mm.  
With a trace of grease, slide each one 100 times. Keep the tightest that still slides freely.  
You can use that carriage and the rail on the first arm. For the second, print the same carriage once more. The brass plates and `stl/carriage.stl` have the 0.15 mm gap.  
If none runs well, buy two 100 mm MGN9 rails with MGN9C carriages. They fit the same holes.

### Check one servo against the prints

Print one elbow cap, one servo plate and the hub first.  
Try each on its servo. The big servo should slide in by hand, and its horn's four holes should meet the hub's.  
If they don't, measure the servo and change the design before you print the rest.

Measure these first. They are [estimates](hardware.md#sizes-the-design-uses), not makers' figures:

- ST3215: how far the horn's face stands above the case. The design has 1.1 mm.
- SC09: the width over its two ears, 32.2 mm in the design, and how far the shaft is from the case's end.

### Mark the magnets

All 130 must face the same way up. Keep them in one stack, mark its top end with a pen, and take each magnet off with that end up.  
**Keep loose magnets away from children and pets.** Swallowed magnets can pull together inside the body, which [can cause serious injury or death](https://www.cpsc.gov/Warnings/2026/CPSC-Warns-Consumers-to-Stop-Using-Magnetic-Chess-Games-Immediately-Due-to-Risk-of-Serious-Injury-or-Death-from-Magnet-Ingestion-Violates-Mandatory-Standard-for-Toys). This is not a child's toy. Throw away any piece that cracks, with its magnet.

### Print the magnets into the pieces

Do this for plates 17 and 18, or `stl/pawn.stl` and the other pieces.  
Set a pause at 2.8 mm in your slicer, when the pockets are still open. The files don't have it.  
Put one magnet in each pocket, marked end up, with a tiny drop of glue so the nozzle can't lift it. Then carry on: the next layers seal it in.  
Keep the print bed at 75 °C or less, because these magnets weaken above 80 °C.  
Try one pawn first. Hold it over a loose magnet that lies marked end up: it should pull, not push.

### Number the servos and center them

Connect one servo at a time to a servo adapter, with the adapter's jumper on B. [Install the program](software.md#install) first.  
Big servos take 12 V. Small servos take 6 V, never 12 V.  
Big servos: ivory shoulder 1, ivory elbow 2, red shoulder 3, red elbow 4.  
Small servos: ivory lift 1, ivory grip 2, red lift 3, red grip 4.  
For each: `python -m lifting_robot servo test`, then `servo number 1` with its own number, then `servo center`. Label it.

### Put the program on the button board

Follow [the software guide](software.md#the-button-board). It is easier now than when the board is taped in.

### Glue on the small servos' horns

Unscrew the round white horns from the four small servos.  
Epoxy one into the recess of each driven finger and each lift gear, and let it set.  
Keep the glue out of the toothed middle.

## Make the base board

### Cut the base board to size

470 x 600 mm. A store can make these cuts.  
Round the corners by tracing a cup about 56 mm wide.

### Drill the bolt and cable holes

Lay the two columns in place and mark through their holes: column centers are 450 mm apart, 75 mm in from the short edges.  
Eight holes of 5.5 mm, two of 16 mm.

### Sand and paint the board

Round the top edge with sandpaper.  
Two coats of green, then varnish.

## Put it together

Do the arm steps with the ivory parts first. The red arm repeats them.

### 1. Screw in the shoulder servo

Slide a big servo up into the column, shaft up.  
Plug one lead of the big line into each of its sockets first.  
From above, drive two M2 x 8 screws through the ledge into it, then push on its horn.

### 2. Press in the shoulder bearings

One bearing down to the ledge, then the spacer, then the other bearing.  
Push only on the outer ring.

### 3. Fasten the hub to the servo

The horn's own middle screw goes in first.  
Lower the brass hub through the bearings onto the horn. It should stop about 0.1 mm above it, so the screws pull it down.  
Four M3 x 12 screws, down the four deep holes.

### 4. Bolt the column to the base

Put the prop under the servo, and feed the servo's lead down through the 16 mm hole.  
Four M5 x 35 bolts, with washers and nuts under the board.

### 5. Screw on the rubber feet

One near each corner and one in the middle.

### 6. Glue in the board's magnets

Turn the four quarters and four trays over. Push one magnet to the bottom of every hole with a pencil, on a drop of epoxy.  
The marked end goes in first, so that it faces up once the board is turned back.  
Check each with a finished piece from above before the glue sets.

### 7. Screw down the chessboard

Set the four quarters midway between the columns, with a1 at the ivory arm's left.  
Two wood screws in each, inside the pockets.

### 8. Add the light squares and trays

A small piece of double-sided tape under each.

### 9. Try the pieces on the board

Each should stand flat, and slide to the middle when you let go of it near there. If one jumps away, its magnet is upside down: print that piece again.  
One spare queen for each side stands in a tray.  
Then put them all away until the arms are tested.

### 10. Dock the console to the board

Butt it against the left edge, with its tongue under the board.  
Three wood screws from below.

### 11. Tape in the electronics

Two servo adapters, the 6 V converter, the button board with its pins up, the fuse holder and two lever connectors. Their places are in [`source/robot.step`](source/robot.step).  
The power socket goes in the back panel.

### 12. Fit the elbow servo

Drop a big servo into the upper arm, shaft down.  
From below, drive two M2 x 8 screws into it, then push on its horn.

### 13. Press in the elbow bearings

From below: bearing, spacer, bearing.

### 14. Mount the lift servo

Slide in a small servo and hold it with the brass plate and two M3 x 8 screws.  
Feed its lead out through the back.

### 15. Screw the rail to the forearm

Five M3 x 10 screws, straight into the printed tower. Their heads must sit below the rail's top.  
Grease the rail lightly.

### 16. Bolt the empty head to the carriage

Slide the printed carriage onto the rail from above, longer end up.  
Four M3 x 12 screws, through the open front. They cut their own thread, so stop when they are snug.  
Slide it up and down: it should run freely.  
With a bought steel carriage, use M3 x 8 screws instead.

### 17. Fit the grip servo

Slide the other small servo into the head.  
Hold it with the face plate and two M3 x 8 screws, in the lower holes. The upper two stay empty for now.

### 18. Add the two fingers

Finger A goes on the servo, by its glued-in horn and the servo's own small screw. Finger B turns on the M4 x 16 screw.  
Mesh the teeth so that the tips close together.  
Tighten the M4 screw, then back it off until the finger moves freely.

### 19. Close the gripper

Open and shut the fingers by hand first. They should move freely.  
Put the cover over the gears. Two M3 x 8 screws go down the holes in its brow.

### 20. Fit the lift gear and its cover

Set the lift servo to its middle and the head halfway up, then push on the brass gear so it meets the rack.  
Fix its horn with the servo's own small screw. Add a little grease.  
Two M3 x 8 screws hold the cover.

### 21. Cover the rack

Two M3 x 8 screws. The lip goes over the teeth, outside the gear.  
Slide the head up and down again. Nothing should rub.

### 22. Join the small servos' leads

Do this on the bench. Cut the plugs off both servos' leads, and thread 1 m of 3-core cable in through the hole on top.  
Pull them out through the window in the forearm's side. Solder red to red, black to black and white to white: the line and both leads.  
Cover each joint with 3 mm heat-shrink, 10 mm long. Tuck the joints in and close the cover with one M3 x 8 screw.

### 23. Loop the grip servo's lead

Lead it out of the head's top, down beside the head, round a loop and up to the hole in the forearm's side.  
Cover the loop with 5 mm spiral wrap. It rolls as the head moves, so check that nothing pulls or rubs over the full 55 mm.

### 24. Join the forearm to the elbow

Set the elbow servo to its middle and hold the forearm at a right angle to the upper arm.  
Push it up through the bearings. Four M3 x 12 screws from below, then press in the brass plug.

### 25. Join the arm to the shoulder

Set the shoulder servo to its middle, and point the arm to the right as you face the board, then about 30 degrees toward the board.  
Four M4 x 20 screws go down into the hub.

### 26. Run the two lines through the arm

Two 3-core cables come up through the base: the big line for both ST3215 servos, and the small line for both SC09 servos.  
The small line is the cable that already hangs from the forearm. Thread it back along the arm.  
Both go along the arm's channel, over the shoulder and through the column's side hole.  
The big line ends in the elbow servo.

### 27. Close the elbow and the arm

First thread the cables through the middle holes of both parts.  
Four M3 x 8 socket screws hold the elbow cap, over the plugs.  
Press in the brass inlay last. It hides the arm's screws and cables.

### 28. Wrap the cables in two arches

Cover the bare cables with spiral wrap, and push its ends into the holes.  
Turn each joint through its travel by hand. Nothing should pull tight.

### 29. Build the red arm the same way

Repeat the arm's steps with the red parts, facing the first arm.

### 30. Fit the power switch and buttons

The switch snaps in below the red line, with its on side toward the back.  
From the back: blue, green, yellow, white, red. Each clamps in with its own nut.

### 31. Wire it, and test it

Power unplugged. Follow [the wiring guide](wiring.md) step by step, up to closing the lid.  
Don't plug any servo in until that guide says so.

### 32. Test the power switch first

Keep hands clear of both arms.  
Switch on: its light comes on. Switch off: the light goes out and both arms must go limp.  
Don't run the arms until this works. The switch is the only stop that works whatever the computer does, so keep it within reach.  
When the power comes back the arms stay limp until someone presses SET UP.

### 33. Close the lid

Four M3 x 8 screws.  
The arms swing about 60 mm past the ends of the base, so leave that space clear.

### 34. Teach it and test it

Follow [the software guide](software.md#one-arm), one arm at a time.
