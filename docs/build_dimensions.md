# Build dimensions (matches current software)

Coordinate frame used in code: origin at **table center**, **+X right**, **+Y toward Black’s side of the table**, mm.

This page explains the numbers. To build the robot, follow the [assembly guide](assembly.md).

Source of truth in software: `chess_robot/config.py`, `chess_robot/geometry.py`, `chess_robot/trajectory.py`. Heights and part sizes: `cad/dimensions.py`, which reads the shared sizes from the software.

---

## 1. Table / grid

| Item | Dimension |
|------|-----------|
| Piece cell size | **50 × 50 mm** |
| Empty separators | **20 mm** wide (between rack and board) |
| Piece columns | **12** (C1…C12 among 50 mm cells only) |
| Full table work surface | **640 × 400 mm** |
| Table left edge | **x = −320** |
| Table right edge | **x = +320** |
| Table bottom edge (White side) | **y = −200** |
| Table top edge (Black side) | **y = +200** |

### Column map (left → right)

| Region | Role | Labels / size |
|--------|------|----------------|
| **C1–C2** | White dead rack | **W1…W16**, 50 mm cells |
| gap | Empty separator | **20 mm** (no pieces) |
| **C3–C10** | Chessboard | **a1…h8**, 50 mm cells |
| gap | Empty separator | **20 mm** (no pieces) |
| **C11–C12** | Black dead rack | **B1…B16**, 50 mm cells |

### Rows (bottom → top)

| Rows | Labels |
|------|--------|
| **R1…R8** | same sense as chess ranks 1…8 |

### Chess play area (physical square centers)

| Square | Center (x, y) mm |
|--------|------------------|
| **a1** | (−175, −175) |
| **h1** | (+175, −175) |
| **a8** | (−175, +175) |
| **h8** | (+175, +175) |
| Board outer extent (play area) | **400 × 400 mm** (8×8 × 50) |
| Board left edge | **x = −200** (start of file a) |
| Board right edge | **x = +200** (end of file h) |

Chessboard is **centered in X** on the 640 mm table (100 mm rack + 20 mm gap each side).

### Dead racks (piece centers)

Fill order: **top → bottom**, two columns, left→right in each row.

**White (C1–C2):** W1 at (−295, +175) … W16 at (−245, −175)

**Black (C11–C12):** B1 at (+245, +175) … B16 at (+295, −175)

### Recommended physical build size

| Piece | Size |
|-------|------|
| Magnetic play surface | at least **700 × 460 mm** (the 640 × 400 mm grid plus a **30 mm** plain border, as in the CAD; pieces detour through it) |
| Baseboard | **900 × 650 mm** |
| Free space for the arms | about **900 × 830 mm**: the elbows swing past the baseboard's long edges |

---

## 2. Arm bases (critical)

| Arm | Base center (x, y) mm | Notes |
|-----|----------------------|--------|
| **White** | **(0, −255)** | **55 mm** outside bottom table edge (edge is y = −200) |
| **Black** | **(0, +255)** | **55 mm** outside top table edge (edge is y = +200) |

Both bases are on the **centerline** of the table in X (x = 0).

**Base setback:** **55 mm** from the outer edge of the first grid row to the **rotation center of joint 1**.

| Arm | Base “forward” heading (local 0°) |
|-----|-----------------------------------|
| White | **+45°** from world +X |
| Black | **−135°** from world +X (180° opposite of White) |

Local 0° = “arm fully straight when J1 = J2 = J3 = 0”.

---

## 3. Link lengths (unequal 3R)

| Link | Length | Joint it leaves |
|------|--------|-----------------|
| **L1** | **200 mm** | Base / shoulder (J1) → elbow (J2) |
| **L2** | **160 mm** | Elbow (J2) → wrist (J3) |
| **L3** | **180 mm** | Wrist (J3) → magnet center |
| **Max reach** | **540 mm** | L1 + L2 + L3 fully straight |

Measure **joint axis → joint axis** (and last axis → magnet center), not outer plastic length.

All rotation axes are vertical and the tool height is fixed. Links 1 and 3 share one height, and link 2 runs below them,
so links 1 and 3 can hit each other. The PC software plans around that with the outlines in `chess_robot/clearance.py`.
Do not make the parts wider without changing them there.

---

## 4. Joint travel (MG995 180°)

Software motor windows:

| Joint | Range | Meaning |
|-------|-------|---------|
| **J1 shoulder** | **−90° … +90°** | 0° = along local forward |
| **J2 elbow** | **0° … +180°** | 0° ≈ open/straight, 180° = fold |
| **J3 wrist** | **0° … +180°** | same idea as elbow |

**Calibrate so:**

| Pose | J1 | J2 | J3 |
|------|----|----|-----|
| **Fully extended (straight)** | **0°** | **0°** | **0°** |
| **Outside rest (park)** | **−45°** | **0°** | **90°** |

Outside rest (keep-out home): **L1+L2 straight** along the long exterior edge; **wrist 90°** bends L3 around the short exterior so arms stay off the board and do not cross each other.

| Arm | Elbow (end L1) | Wrist (end L2) | Tool | Corridor |
|-----|----------------|----------------|------|----------|
| White | (200, −255) | (360, −255) | **(360, −75)** | bottom → right outside |
| Black | (−200, +255) | (−360, +255) | **(−360, +75)** | top → left outside |

Leave ~**5°** software margin inside hard stops for normal IK motion (home is an explicit pose; elbow 0° at rest is intentional).

---

## 5. Pieces / magnet path

| Item | Spec |
|------|------|
| Puck diameter (planner) | **30 mm** |
| Clearance between pucks | **2 mm** (planner keeps centers ≥ **32 mm** apart on path) |
| Suggested cell magnet | weak snap under **cell center** |
| Arm electromagnet | on tool; dwell **0.5 s** pickup and **0.5 s** release |
| Magnet height | **fixed**: 5.3 mm above the surface, 1.2 mm above a 4.1 mm puck |
| Puck | 4 mm high, 25 × 1 mm steel disc in the top |

---

## 6. Software staging points (optional physical marks)

Not mandatory as hardware, but IK expects these if used:

| Name | (x, y) mm |
|------|-----------|
| White buffer | **(−370, 0)** — 50 mm left of table |
| Black buffer | **(+370, 0)** — 50 mm right of table |
| Park (logical) | same as base XY; actual folded tool is offset along base line |

---

## 7. One-page sketch (top view)

```
                    Black base (0, +255)
                           ●
                    ← 55 mm →
  y=+200 ┌────┬┬──────────────────┬┬────┐
         │ W  ││     a8 … h8      ││ B  │
         │rack││     (400×400)    ││rack│
  y=0    │C1-2││     C3 … C10     ││C11-12
         │    ││     a1 … h1      ││    │
  y=-200 └────┴┴──────────────────┴┴────┘
         x=-320   20mm    x=0   20mm  x=+320
                    ← 55 mm →
                           ●
                    White base (0, −255)
```

White rack **C1–C2**, **20 mm** gap, chess **C3–C10**, **20 mm** gap, Black rack **C11–C12**.

---

## 8. Build checklist (what to hit exactly)

1. **Table:** **640 × 400 mm** grid plus a flat **30 mm** border on every side — 50 mm piece cells + **20 mm** live/dead gaps
2. **Chess area:** centers from **(−175, −175)** to **(+175, +175)** (still centered)
3. **Bases:** **(0, ±255)** (55 mm off first grid row edge), rotation axes vertical
4. **Links:** **200 / 160 / 180 mm** axis-to-axis
5. **Servo zero:** **0 / 0 / 0** = fully straight along **+45°** (White) / **−135°** (Black)
6. **Outside rest:** **−45 / 0 / 90** — L1+L2 straight on long exterior; L3 bends around short exterior
7. **Pucks ~30 mm** diameter, steel insert; weak cell magnets at centers
8. **Keep arms planar**; one fixed working height for the magnet face

---

## 9. Heights (above the play surface)

| Level | From | To |
|-------|------|----|
| Puck with label | 0 | 4.1 mm |
| Magnet face | 5.3 mm | |
| Link 2 | 8 mm | 24 mm |
| Bearing rings | 25 mm | 28 mm |
| Links 1 and 3 | 28 mm | 69 mm |
| Servo tops | | 98 mm |
| Camera | about 750 mm | |

## 10. Still open

Servo type and puck diameter are settled by the
[precision test](hardware.md#precision-test-do-this-before-building-the-second-arm) on the first arm.

---

## Related docs

- [Parts list](parts_list.md)
- [Assembly guide](assembly.md)
- [Hardware bring-up](hardware.md)
- [Architecture](architecture.md)
- [Fault recovery](fault_recovery.md)
