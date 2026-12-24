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
- Soldering iron
- Multimeter

## Before you start

### Check one servo against the prints

Print one elbow cap, one servo plate and the hub first.  
Try each on its servo. The big servo should slide in by hand, and its horn's four holes should meet the hub's.  
If they don't, measure the servo and change the design before you print the rest.

### Number the servos and center them

Connect one servo at a time to a servo adapter, with the adapter's jumper on B. [Install the program](software.md#install) first.  
Big servos take 12 V. Small servos take 6 V, never 12 V.  
Big servos: ivory shoulder 1, ivory elbow 2, red shoulder 3, red elbow 4.  
Small servos: ivory lift 1, ivory grip 2, red lift 3, red grip 4.  
For each: `python -m lifting_robot servo test`, then `servo number 1` with its own number, then `servo center`. Label it.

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
From above, drive two M2 x 6 screws through the ledge into it.

### 2. Press in the shoulder bearings

One bearing down to the ledge, then the spacer, then the other bearing.  
Push only on the outer ring.

### 3. Fasten the hub to the servo

Lower the brass hub through the bearings onto the servo's horn.  
Four M3 x 12 screws, down the four deep holes.

### 4. Bolt the column to the base

Put the prop under the servo, and feed the servo's lead down through the 16 mm hole.  
Four M5 x 35 bolts, with washers and nuts under the board.

### 5. Screw on the rubber feet

One near each corner and one in the middle.

### 6. Screw down the chessboard

Set the four quarters midway between the columns, with a1 at the ivory arm's left.  
Two wood screws in each, inside the pockets.

### 7. Add the light squares and trays

A small piece of double-sided tape under each.

### 8. Try the pieces on the board

Each should stand flat inside its square. One spare queen for each side stands in a tray.  
Then put them all away until the arms are tested.

### 9. Dock the console to the board

Butt it against the left edge, with its tongue under the board.  
Three wood screws from below.

### 10. Tape in the electronics

Two servo adapters, the 6 V converter and the relay. Their places are in [`source/robot.step`](source/robot.step).  
Set the converter to 6.0 V with a multimeter before you connect anything to it.

### 11. Fit the elbow servo

Drop a big servo into the upper arm, shaft down.  
From below, drive two M2 x 6 screws into it.

### 12. Press in the elbow bearings

From below: bearing, spacer, bearing.

### 13. Mount the lift servo

Slide in a small servo and hold it with the brass plate and two M3 x 8 screws.  
Feed its lead out through the back.

### 14. Screw the rail to the forearm

Five M3 x 10 screws, straight into the printed tower.  
Keep the carriage on the rail. Its balls fall out if it slides off.

### 15. Bolt the empty head to the carriage

Four M3 x 8 socket screws, through the open front.  
Slide it up and down: it should run freely.

### 16. Fit the grip servo

Slide the other small servo into the head.  
Hold it with the face plate and two M3 x 8 screws, in the lower holes. The upper two stay empty for now.

### 17. Add the two fingers

Finger A goes on the servo, by its glued-in horn and the servo's own small screw. Finger B turns on the M4 x 16 screw.  
Mesh the teeth so that the tips close together.  
Tighten the M4 screw, then back it off until the finger moves freely.

### 18. Close the gripper

Open and shut the fingers by hand first. They should move freely.  
Put the cover over the gears. Two M3 x 8 screws go down the holes in its brow.

### 19. Fit the lift gear and its cover

Set the lift servo to its middle and the head halfway up, then push on the brass gear so it meets the rack.  
Fix its horn with the servo's own small screw. Add a little grease.  
Two M3 x 8 screws hold the cover.

### 20. Cover the rack

Two M3 x 8 screws. The lip goes over the teeth, outside the gear.  
Slide the head up and down again. Nothing should rub.

### 21. Join the forearm to the elbow

Set the elbow servo to its middle and hold the forearm at a right angle to the upper arm.  
Push it up through the bearings. Four M3 x 12 screws from below, then press in the brass plug.

### 22. Join the arm to the shoulder

Set the shoulder servo to its middle, and point the arm to the right as you face the board, then about 30 degrees toward the board.  
Four M4 x 20 screws go down into the hub.

### 23. Run the cables through the arm

Solder 3-core cable onto the servo leads and cover each joint with heat-shrink.  
Big servos share one line and small servos share another. Leave the elbow a loose 50 mm, and the grip servo 80 mm for its lift.

### 24. Close the elbow and the arm

First thread the cables through the middle holes of both parts.  
Four M3 x 8 screws hold the elbow cap.  
Press in the brass inlay last. It hides the arm's screws and cables.

### 25. Wrap the cables in two arches

Cover the bare cables with spiral wrap, and push its ends into the holes.  
Turn each joint through its travel by hand. Nothing should pull tight.

### 26. Build the red arm the same way

Repeat the arm's steps with the red parts, facing the first arm.

### 27. Fit the lamp and stop button

Both clamp in the lid with their own nuts.

### 28. Wire the power

Power unplugged. Lid off.  
12 V socket, then the fuse, then the relay's switch contacts.  
After the relay: one branch to the big servos' adapter, one through the 6 V converter to the small servos' adapter.  
The relay's coil runs from the fuse through the stop button's normally closed contact.  
The lamp goes after the relay, so it is lit only when the arms have power.

### 29. Connect the arms and the computer

Run the four servo lines under the board, in cable clips, and out of the way of the feet.  
Both arms' big servos join one adapter, and the small ones the other.  
Plug both adapters into the USB hub.

### 30. Test the stop button first

Keep hands clear of both arms.  
Plug in, check that the lamp lights, then press stop: the lamp must go out and both arms must go limp.  
Don't run the arms until this works. After a stop the program stays stopped until you type `go`.

### 31. Close the lid

Four M3 x 8 screws.  
The arms swing about 60 mm past the ends of the base, so leave that space clear.

### 32. Teach it and test it

Follow [the software guide](software.md#one-arm), one arm at a time.
