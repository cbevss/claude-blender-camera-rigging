# Basic: one product orbit

A 50 degree orbit round a generated speaker over 96 frames at 24 fps, 70 mm, f/4, with sine ease in and out.

From the repository root:

```bash
blender -b -t 4 --python-exit-code 1 --python scripts/rig_build.py -- --spec examples/basic/orbit.json --scene examples/demo_set.py --save out/basic.blend --render out/basic --resolution 640x360 --frames 1,32,64,96
blender -b -t 4 out/basic.blend --python-exit-code 1 --python scripts/rig_check.py -- --subject Product --crop 9:16 --report out/basic-check.json
python scripts/contact_sheet.py --dir out/basic --out out/basic.jpg --width 300 --guides --crop 9:16 --labels "orbit=Orbit with EBU R 95 guides and 9:16 crop"
```

Expected: four stills with the speaker centred and the badge moving across its face. The check exits 0 with one warning, `pan_speed`, peaking near 0.68 frame widths per second: the subject stays still while the background drifts faster than the pan guideline. The blurred posts and the tracked subject make that acceptable here; for a sharp background, narrow `azimuth_deg` or lengthen `frames`.

Status: Tested with Blender 5.3.1 (Cycles CPU, Windows).
