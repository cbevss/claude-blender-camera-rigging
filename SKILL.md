---
name: blender-camera-rigging
description: "Builds Blender camera rigs in Python from empties and constraints: orbit, dolly, crane and follow-path rigs, focus targets, lens and sensor setup, noise-modifier shake, camera-to-marker cuts, framing guides and per-frame shot checks. Use when a camera rolls, flips, drifts off subject, will not follow a curve, shake does nothing, or cuts use the wrong camera. Not for choosing moves (cinematic-camera-movement) or depth-of-field design (cinematic-depth-of-field)."
license: MIT
compatibility: "Blender 4.4 or later for the rig scripts (slotted actions); tested on 5.3.1. Python 3.10+ for the calculator and checks outside Blender; Pillow for contact sheets."
metadata:
  author: cbevs
  version: "1.0.0"
  collection: cinematic-production-skills
  category: blender
---

# Blender Camera Rigging

Build cameras that a script can rebuild, a director can retime and a check can pass or fail. The core principle is one job per object: empties move, one head empty aims, the camera sits at zero and carries only shake. Animating a camera's own location and rotation by hand mixes those jobs, so nothing can be changed without redoing the rest.

```text
RIG_<name>_<movers>   position: orbit yaw, rail cart, boom, path carriage
RIG_<name>_head       aim: exactly one Track To constraint
RIG_<name>_cam        zero local transform; lens, focus, delta-channel shake
RIG_<name>_aim        what the head looks at
RIG_<name>_focus      what depth of field measures to
```

## Settle first

Inspect before asking: Blender version, scene unit scale, subject size in metres, fps, render resolution and pixel aspect, existing cameras, markers and actions.

Ask only what changes the build: delivery aspects and crops that must survive; a real camera or lens to match; the shot list with frame ranges; how still the camera should feel. `templates/rig-brief.md` is the form.

## Choose the approach

| Need | Use | Avoid |
|---|---|---|
| Circle a product, subject held | `orbit` rig (yaw empty, offset head) | Keying location on an arc: it cuts the chord between keys |
| Straight push-in, pull-out, track | `dolly` rig, `look: aim` | Scaling focal length instead of moving |
| True truck or dolly with no pan | `dolly` rig, `look: locked` | A Track To, which turns it into a pan |
| Rise or descend while swinging | `crane` rig | Independent height and position keys |
| Curved or S-shaped route at even speed | `path` rig, Offset Factor | Keying the curve's Evaluation Time on uneven splines by eye |
| Look where you travel | `path` rig, `look: path` | A target dragged ahead by hand |
| Subject size held, background stretching | `dolly_zoom: true` (baked lens keys) | Hand-keyed zoom: two lens keys drift between the ends |
| Looking straight down, or passing over the top | `screen_up` on the rig (the horizontal look direction at the start) | Default Track To: it rolls 180 degrees at the zenith |
| Operator feel | `shake` preset on the camera | Noise on the rig's movers, or hand-keyed jitter |
| Several cameras in one timeline | camera-bound markers (`cuts`) | Rendering separate files and hoping the frames line up |

## Workflow

1. **Write the spec** (start from `templates/rig-spec.json`). Positions in metres, frames inclusive; set `resolution` to the delivery master, because framing is judged in that shape. Misspelt keys are errors. Exit: `rig_build.py --check-only` prints "spec is valid".
2. **Size the lens and distance** with `lens_calc.py frame` and `fov`; check the portrait crop early. Exit: subject fill fraction is a number, not a guess.
3. **Build** with `rig_build.py` (`--scene` for a generated set, or open the shot's `.blend`). Rebuilding replaces `RIG_<name>` instead of adding `.001` copies. Exit: the printed rig list matches the spec.
4. **Check every frame** with `rig_check.py --subject ... --crop 9:16`. Name the mesh, a parent of meshes or a collection; without `--subject`, framing, crops and line of sight are not judged. Exit: exit code 0; each remaining warning has a written reason.
5. **Look at it.** Render first, middle and last frames of each rig and make a strip with `contact_sheet.py --guides`. Exit: you have opened the image and the framing is what was asked for.
6. **Add shake last**, after the locked version passes, then re-run step 4. Exit: subject still inside frame on every frame.
7. **Bind cuts** with `bind_markers.py`. Exit: "every frame verified".

## Rules and reasons

- **Aim with Track To (`TRACK_NEGATIVE_Z`, `UP_Y`).** Damped Track does not hold the horizon: looking 19 degrees down, it rolled 8 degrees at 45 degrees of azimuth, 19 at 90, and was upside down at 180 in testing.
- **Never put shake on a constrained camera.** Constraints evaluate after the object's own transform, so Track To cancels delta rotation completely. Shake the child camera.
- **A Noise modifier needs a keyframe.** On an F-Curve with no keys it evaluates but is never applied. Key 0 first.
- **Noise "Replace" is additive.** The output is value + (noise - 0.5) x strength, so it centres on the keyed value. "Add" shifts the mean by half the strength.
- **Strength is not amplitude.** With Blender's current noise at depth 0 and a whole-number Phase, rms is 0.126 x Strength and peaks reach 0.33 x Strength. Frequency is about 0.537 x fps / Scale.
- **Follow Path: carriage at the origin, curve `use_path` on.** The object's own location is added to the path point, and with `use_path` off the constraint does nothing.
- **Animate `offset_factor` with Fixed Position.** It is a fraction of arc length, so easing is what you keyed. Without Fixed Position the camera stays put until the curve's Evaluation Time is animated.
- **Set `sensor_fit` knowingly.** AUTO puts the 36 mm on the longer side: a 35 mm lens sees 54.4 degrees across a 16:9 frame and 32.3 across 9:16.
- **Markers beat `scene.camera`.** At render time the marker's camera wins over one set by script. Remove camera markers to render a single camera. Cameras hidden from render are skipped.
- **Blender's default safe areas are not EBU R 95.** Margins are measured against half the frame; set title (0.10, 0.10) and action (0.07, 0.07).
- **No `action.fcurves`.** It was removed in 5.0. Use `riglib.fcurve(obj, path, index)`, or on 5.x only `bpy_extras.anim_utils.action_get_channelbag_for_slot` (absent from the 4.4 and 4.5 API).

## Failure, cause, fix

| Failure | Cause | Fix |
|---|---|---|
| Camera flips as it passes overhead | Up vector undefined near the zenith | `screen_up: [0, 1, 0]` (Target Z) |
| Horizon tilted | Damped Track, or rotated aim/parents with Target Z | Track To; keep the head's parents level |
| Path camera sits off the curve | Carriage has a non-zero location | Zero it |
| Path camera does not move | `use_path` off, or nothing animated | Turn on, key Offset Factor |
| Shake invisible | No keyframe on the curve, or constraint on the camera | Use `shake_apply.py` |
| Shake strobes | Scale under about 1.8 frames | Lower the frequency |
| Wrong camera in a render | Marker binding overrides | Fix the cut list, or delete markers |
| Vertical delivery too tight | AUTO fit swapped to the vertical axis | Recompute with `lens_calc.py`, widen or move back |
| `.001` duplicates after re-running | Script appends objects | Delete the rig collection first (the builder does) |

## Acceptance criteria

- `rig_check.py` exits 0 on the whole frame range: head roll at most 0.5 degrees, aim and subject at least 5 % inside frame and every requested crop, camera at least 5 cm from geometry, line of sight clear.
- Pan speed at most 1/7 frame width per second (24 fps, 180 degree shutter), or the warning is accepted with a reason: a tracked, sharp subject over a soft background is the usual one.
- Every frame of the cut list uses its named camera; no gaps or overlaps; no shot under the agreed minimum.
- Rebuilding from the spec gives the same rig with no duplicates.
- A frame strip has been rendered and looked at.

## Scripts

Run Blender ones with `--python-exit-code 1`, or a Python error still exits 0.

```bash
python "${CLAUDE_SKILL_DIR}/scripts/lens_calc.py" frame --size 0.3x0.45 --focal 85 --fill 0.7
python "${CLAUDE_SKILL_DIR}/scripts/rig_build.py" --spec spec.json --check-only
blender -b -t 4 shot.blend --python-exit-code 1 --python "${CLAUDE_SKILL_DIR}/scripts/rig_build.py" -- --spec spec.json --save rigged.blend --render stills
blender -b -t 4 rigged.blend --python-exit-code 1 --python "${CLAUDE_SKILL_DIR}/scripts/rig_check.py" -- --subject Product --crop 9:16 --report check.json
python "${CLAUDE_SKILL_DIR}/scripts/shake_apply.py" --preset handheld-calm --focal 85 --plan
blender -b -t 4 rigged.blend --python-exit-code 1 --python "${CLAUDE_SKILL_DIR}/scripts/shake_apply.py" -- --camera RIG_hero_cam --preset handheld-calm --save shaken.blend
blender -b -t 4 rigged.blend --python-exit-code 1 --python "${CLAUDE_SKILL_DIR}/scripts/bind_markers.py" -- --cuts cuts.json --save cut.blend
python "${CLAUDE_SKILL_DIR}/scripts/contact_sheet.py" --dir stills --out strip.jpg --guides --crop 9:16
```

`rigmath.py` holds the maths and validators (no bpy). `riglib.py` is the importable builder for scripts that need more than the spec offers.

## Read when

| File | Open it when |
|---|---|
| `references/fundamentals.md` | You need the constraint, lens, noise or marker model, with formulas |
| `references/workflows.md` | Building a particular rig, rack focus, dolly zoom, recutting, matching a real camera |
| `references/advanced-techniques.md` | Layering shake, blending rigs, overhead moves, loops, retiming, handing files to a farm |
| `references/compatibility.md` | The Blender version is not 5.3 |
| `references/troubleshooting.md` | Something misbehaves and the table above does not cover it |
| `references/quality-control.md` | Signing off a shot |
| `references/sources.md` | A claim needs its source |
| `examples/basic/README.md` | A single orbit, end to end |
| `examples/intermediate/README.md` | All four rigs from one spec |
| `examples/advanced/README.md` | Three cameras, markers, dolly zoom, rack focus and shake |
| `templates/rig-spec.json` | Writing a spec: every field in use |
| `templates/cuts.json`, `templates/rig-limits.json`, `templates/rig-brief.md` | Cut list, check thresholds, shot brief |

## Related skills

- `cinematic-camera-movement`: which move, how fast and why. This skill builds what it chose.
- `cinematic-depth-of-field`: aperture, blur size and rack timing. Here: the focus object and f-stop plumbing.
- `cinematic-motion-blur`: shutter settings.
- `blender-python`: headless scripting, context and API foundations.
- `exploded-view-animation`: the animation the camera may need to frame.

If a neighbour is not installed, say which part of the request falls outside this skill, apply a sensible default (24 fps, 180 degree shutter, ease in and out), and continue.
