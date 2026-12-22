# Printable parts

`stl/` is ready to print, `step/` opens in any CAD program, and `print/` holds the board and puck artwork (print at 100 %).
Start with the [assembly guide](../docs/assembly.md).

Everything is generated. Change a size in `dimensions.py`, then run:

```
pip install -r cad/requirements.txt
python cad/build_parts.py     # stl/ and step/
python cad/check_fit.py       # no part may touch another, in many arm poses
python cad/print_sheets.py    # print/
python cad/render.py          # pictures in the docs
```

Link lengths, base positions and outlines are not in this folder. They come from `chess_robot/config.py` and
`chess_robot/clearance.py`, so the parts and the motion planning always agree. `tests/test_printed_parts.py` fails if
the exported files are out of date.
