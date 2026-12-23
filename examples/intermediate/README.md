# Intermediate: four rigs from one spec

`four-rigs.json` builds an orbit, a dolly push-in, a crane rise and a follow-path move round the same product, each with its own frame range, so a director can compare them.

```bash
blender -b -t 4 --python-exit-code 1 --python scripts/rig_build.py -- --spec examples/intermediate/four-rigs.json --scene examples/demo_set.py --save out/four.blend --render out/four --resolution 640x360
python scripts/contact_sheet.py --dir out/four --out out/four.jpg --width 300 --labels orbit=Orbit dolly=Dolly crane=Crane path=Follow-path
```

Check one rig at a time, naming its camera and frames:

```bash
blender -b -t 4 out/four.blend --python-exit-code 1 --python scripts/rig_check.py -- --camera RIG_dolly_cam --frames 101 172 --subject Product
```

Expected: first, middle and last frame of each rig. All four exit 0. The dolly is clean (peak 0.12 frame widths per second); orbit (1.17), crane (0.46) and follow-path (1.92) warn about pan speed because each sweeps tens of degrees in three seconds. Those are comparison moves: a finished shot would take longer or travel less.

Status: Tested with Blender 5.3.1 (Cycles CPU, Windows).
