# Advanced: a two-second spot from three cameras

`spot.json` cuts together, on camera markers:

| Frames | Camera | Technique |
|---|---|---|
| 1-18 | `reveal` | Crane settling towards the product, ease out |
| 19-33 | `vertigo` | Dolly zoom, 35 mm backing off while the lens lengthens to hold the product's size |
| 34-48 | `hand` | 75 mm close shot, f/1.4, rack focus from the posts to the badge, calm handheld matched to 50 mm |

```bash
blender -b -t 4 --python-exit-code 1 --python scripts/rig_build.py -- --spec examples/advanced/spot.json --scene examples/demo_set.py --save out/spot.blend --render out/spot --animation --resolution 480x270 --samples 16 --report out/spot.json
blender -b -t 4 out/spot.blend --python-exit-code 1 --python scripts/rig_check.py -- --subject Product --report out/spot-check.json
python scripts/contact_sheet.py --dir out/spot --out out/spot.gif --gif --fps 12 --step 2 --width 480 --colors 255
```

Expected: 48 frames with two hard cuts. The check exits 0 with `pan_speed` warnings on the reveal (peak 0.55 widths per second) and briefly on the dolly zoom.

The shots are deliberately short so the render stays small; give each at least a second or two in a real edit.

Status: Tested with Blender 5.3.1 (Cycles CPU, Windows). The committed preview is `assets/previews/advanced-cuts.gif`.
