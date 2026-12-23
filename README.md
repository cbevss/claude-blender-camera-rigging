<p align="center">
  <img src="assets/banner.svg" alt="Blender Camera Rigging: Camera rigs built from constraints instead of hand-keyed transforms" width="100%">
</p>

# Blender Camera Rigging

> With this skill Claude Code builds Blender camera rigs from empties and constraints, cuts between them on timeline markers and checks every frame against numeric limits.

[![Validate](https://github.com/cbevss/claude-blender-camera-rigging/actions/workflows/validate.yml/badge.svg)](https://github.com/cbevss/claude-blender-camera-rigging/actions/workflows/validate.yml)
[![Release](https://img.shields.io/github/v/release/cbevss/claude-blender-camera-rigging?sort=semver)](https://github.com/cbevss/claude-blender-camera-rigging/releases)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Agent Skills](https://img.shields.io/badge/Agent%20Skills-compatible-informational)](https://agentskills.io)
[![Claude Code](https://img.shields.io/badge/Claude%20Code-skill-8A63D2)](https://code.claude.com/docs/en/skills)

A camera keyed by hand mixes position, aim and operator feel in the same six channels. The rigs here give each its own object, so one can be changed without redoing the others, and a JSON spec rebuilds the whole set.

The skill also records behaviour that is easy to get wrong, measured in Blender 5.3.1: the calibration of the Noise F-modifier, what the AUTO sensor fit does to vertical frames, why shake vanishes on a tracked camera, and what Blender's default safe areas really measure.

![Three cameras cut on timeline markers: a crane settle, a dolly zoom and a handheld rack focus](assets/previews/advanced-cuts.gif)

*`scripts/rig_build.py` with `examples/advanced/spot.json`, Blender 5.3.1 Cycles CPU, 480x270, every second frame assembled by `scripts/contact_sheet.py`.*

## What it does

- Builds orbit, dolly, crane and follow-path rigs, each with a head that aims, a camera at zero transform, an aim point and a focus target.
- Sets lens, sensor (presets or millimetres from a data sheet) and fit, delivery resolution, rack focus, composition guides and EBU R 95 safe areas.
- Bakes dolly zooms to lens keys.
- Adds layered handheld, walking, vehicle and impact shake with Noise F-modifiers, repeatable by seed.
- Binds cameras to timeline markers from a cut list and verifies every frame.
- Fails shots on roll, subject out of frame or delivery crop, geometry too close or line of sight blocked; warns on pan speed and focal length.
- Calculates field of view, framing distance, crane angles, dolly-zoom lengths and noise settings without Blender.

## Use cases

- A product film that needs the same orbit on twelve colourways: one spec, many scenes.
- A 16:9 master that must also survive a 9:16 crop, checked frame by frame before rendering.
- A crane or fly-through that the director keeps retiming.
- Three angles of one action in a single timeline, cut on markers.
- A locked-off render that looks sterile and needs a little operator movement that can be turned down again.

## Install

Requires [Claude Code](https://code.claude.com/docs/en/setup). The commands use the [`skills` CLI](https://github.com/vercel-labs/skills), which needs Node.js 22.20 or newer.

Every project on this machine:

```bash
npx skills add cbevss/claude-blender-camera-rigging --agent claude-code --global --yes
```

One project (run in the project root):

```bash
npx skills add cbevss/claude-blender-camera-rigging --agent claude-code --yes
```

Without Node.js, clone the repository into your skills folder under the skill's name:

```bash
git clone https://github.com/cbevss/claude-blender-camera-rigging.git ~/.claude/skills/blender-camera-rigging
```

On Windows PowerShell use `git clone https://github.com/cbevss/claude-blender-camera-rigging.git "$HOME\.claude\skills\blender-camera-rigging"`. For a single project, clone into `.claude/skills/blender-camera-rigging` inside it.

Start a new Claude Code session, or run `/reload-skills`, then type `/blender-camera-rigging`.

To update: `npx skills update blender-camera-rigging --global`. To remove: `npx skills remove blender-camera-rigging --global --agent claude-code`.

To install the whole collection, see [Cinematic Production Director](https://github.com/cbevss/claude-cinematic-production-director).

## Use

Claude loads the skill when a request matches its description, or you can call it: `/blender-camera-rigging rig a 4 second orbit round the bottle`.

```text
Rig a slow 30 degree orbit round the Bottle object, 85 mm, and make sure it survives a 9:16 crop.
My camera flips upside down when it goes over the top of the model. Fix the rig.
Build a crane that starts at table height and ends 2 m up, looking at the watch the whole way.
Add calm handheld to the close-up only, and keep it the same size on screen as on the wide lens.
Cut between these three cameras on markers: 0-2 s wide, 2-3 s detail, 3-4 s hero.
Do a dolly zoom on the headphones while the room behind them stretches.
The camera will not follow my Bezier curve. It just sits at one end.
Check this shot: anything clipping, out of frame, or panning too fast?
```

## Example output

`scripts/rig_build.py` with `examples/intermediate/four-rigs.json`, assembled by `scripts/contact_sheet.py` (Blender 5.3.1 Cycles CPU): first, middle and last frame of the crane, dolly, orbit and follow-path rigs on a generated set.

![Frame strip of four rigs](assets/previews/four-rigs-strip.jpg)

The basic orbit with EBU R 95 guides (red action, green graphics) and the 9:16 crop (yellow) drawn by `scripts/contact_sheet.py --guides --crop 9:16`:

![Orbit frame strip with safe areas and vertical crop](assets/previews/orbit-strip.jpg)

The check on the advanced example printed:

```text
rig_check: warning: RIG_reveal_cam: pan_speed on 14 frame(s) 2-15, e.g. 0.55
rig_check: warning: RIG_vertigo_cam: pan_speed on 6 frame(s) 23-28, e.g. 0.164
rig_check: 48 frames, 2 issue(s), peak pan 0.550 widths/s
```

## Compatibility

| Item | Status |
|---|---|
| Blender 5.3.1, Windows 11, background, Cycles CPU | Tested |
| Calculator and tools on Python 3.13 | Tested |
| Blender 4.4, 4.5 LTS and 5.0 to 5.2 | Documented, not tested |
| Blender 4.2 LTS and earlier | Not supported (documented, not tested) |
| EEVEE rendering through `rig_build.py` | Documented, not tested |
| Linux and macOS with Blender | Conceptual |

Details and API differences are in [references/compatibility.md](references/compatibility.md).

## Requirements

To use the guidance: Claude Code.

To run the scripts:

- Blender 4.4 or later (tested on 5.3.1) for building, shake, markers, checks and baking.
- Python 3.10 or later for `lens_calc.py`, spec and cut validation, `shake_apply.py --plan` and re-judging saved samples.
- Pillow for `contact_sheet.py`.

## Repository structure

```text
SKILL.md                    working instructions for Claude
references/                 model, procedures, advanced use, compatibility, troubleshooting, QC, sources
scripts/rigmath.py          maths, shake planning, validators (no bpy)
scripts/riglib.py           rig builders, shake, markers, baking (bpy)
scripts/rig_build.py        spec to rigs; save and render
scripts/shake_apply.py      add, clear or plan shake
scripts/bind_markers.py     cut list to camera markers
scripts/rig_check.py        per-frame shot check
scripts/lens_calc.py        lens and rig calculator
scripts/contact_sheet.py    frame strips and GIFs
scripts/validate.py         repository validator
examples/                   generated set and three tiers
templates/                  full spec, cut list, limits, shot brief
tests/                      unit, command-line and Blender integration tests
assets/                     banner and previews
```

## Testing and validation

```bash
python -m pip install -r tests/requirements.txt
python scripts/validate.py
python -m pytest tests -q
```

The unit tests cover the optics and geometry against known values, noise calibration arithmetic, spec and cut-list errors, check severities, shipped specs and every script's `--help`. `tests/test_blender.py` runs Blender: camera positions against the maths, aim and level, overhead stability, marker selection and rebinding after a rebuild, the shot check on parented, hidden, blocked and missing subjects, shake size and removal, dolly zoom, focus rack, camera baking and the portrait sensor fit. It is skipped when Blender is not found; put `blender` on PATH or set `RIG_BLENDER`.

Local result: 57 passed, 0 failed, 0 skipped, with Blender 5.3.1, Python 3.13 and pytest 9.2.0 on Windows 11. CI runs the validator and the tests on Ubuntu without Blender, so the integration tests are skipped there.

Not tested: other Blender versions and operating systems, EEVEE, render farms, export of baked cameras to other software, and matching against real footage.

## Troubleshooting

- A script errors but the command reports success: pass `--python-exit-code 1` to Blender.
- The camera spins near the top of a move: add `screen_up` to the rig.
- Shake does nothing: the curve has no keyframe or the camera itself is constrained; use `shake_apply.py`.
- A render uses the wrong camera: camera markers override `scene.camera`.
- The vertical render is much tighter than expected: AUTO sensor fit; run `lens_calc.py fov --res 1080x1920`.

More in [references/troubleshooting.md](references/troubleshooting.md).

## FAQ

**Does it need an add-on?** No. Everything is native objects, constraints and modifiers.

**Can I edit a rig by hand afterwards?** Yes. Move or re-key the empties. Re-running the builder with the same rig name replaces that rig, hand edits included.

**Why empties instead of armatures?** A rig of four or five objects is easier to inspect and script than bones, and none of these rigs needs posing. If you animate by hand in the viewport, Blender's [Add Camera Rigs](https://extensions.blender.org/add-ons/add-camera-rigs/) extension provides bone-based dolly and crane rigs with on-screen controls.

**Will it rig my existing animated camera?** Not in place. It builds a new rig beside it; `references/workflows.md` covers copying position and lens across.

**Are the shake presets measured from real operators?** No. They are starting values; amplitudes and frequencies are yours to change in `rigmath.SHAKE_PRESETS`. The [Camera Shakify](https://github.com/EatTheFuture/camera_shakify) add-on ships a separate library of shake data.

## Known limitations

- One move per rig: a start state and an end state, with optional radius, height or arm changes. Multi-key choreography is added by keying the movers afterwards.
- The path rig uses automatic Bezier handles.
- Occlusion is a single ray to the aim point or subject centre, and framing uses bounding boxes.
- A camera inside a closed mesh is not detected.
- No motion tracking, lens distortion or footage matching.
- Noise does not loop.

## Related skills

- [cinematic-camera-movement](https://github.com/cbevss/claude-cinematic-camera-movement): choosing the move, its speed and meaning.
- [cinematic-depth-of-field](https://github.com/cbevss/claude-cinematic-depth-of-field): aperture, bokeh and rack timing.
- [cinematic-motion-blur](https://github.com/cbevss/claude-cinematic-motion-blur): shutter and blur settings.
- [blender-python](https://github.com/cbevss/claude-blender-python): headless automation and the bpy API.
- [exploded-view-animation](https://github.com/cbevss/claude-exploded-view-animation): assemblies the camera has to keep readable.

The whole collection: [Cinematic Production Director](https://github.com/cbevss/claude-cinematic-production-director).

## Contributing

Corrections and tested improvements are welcome; see [CONTRIBUTING.md](CONTRIBUTING.md).

If this skill saves you time, a star helps other people find it.

## License

[MIT](LICENSE). The previews are renders of geometry generated by `examples/demo_set.py`; no third-party assets are included.
