# Advanced techniques

## Separate intention from noise

Keep three independent layers so each can be revised alone: the move (movers), the aim (head and aim empty), the operator (shake on the camera's delta channels). A client asking for "the same move, calmer" changes one number (`amount`); "same framing, start lower" changes one height.

## Human aim instead of a perfect lock

Track To holds the aim point at dead centre, which reads as mechanical on handheld work. Options, cheapest first:

1. Rotation shake on the camera already breaks the lock.
2. Animate the aim empty: drift it a few centimetres, or lead a moving subject by 2 to 4 frames.
3. Lag: bake the aim's motion from the subject with a delay, by keying the aim empty from the subject position at `frame - n`.

Off-centre composition is better done with `shift_x`/`shift_y` than by moving the aim: shift does not change perspective, and the aim stays on the thing that matters for dolly zoom and checks.

## Weight

Constant-speed starts and dead stops look like software. `ease` gives a sine profile with peak speed 1.57 times the mean. For a move that starts fast and settles (a heavy head catching up), use `ease_out` and hold at least 8 frames on the end frame before the cut. For an overshoot, key a third value slightly past the end and return, on the mover, not the camera.

## Blending between two rigs

To travel from one rig's viewpoint into another's in one shot, make a third camera and give it two Copy Transforms constraints targeting the two rig cameras, then animate the second constraint's influence from 0 to 1. Rotation is interpolated between the two, so check roll mid-blend. Copy the lens separately: constraints move objects, not camera data.

## Overhead moves

`screen_up` sets the aim empty's Z and turns on Target Z. Choose the world direction that should be at the top of frame at the zenith (usually +Y). The image's up is that vector flattened into the frame. With `[0, 1, 0]` and the camera on the -Y side, every downward view is upright, from a few degrees below horizontal to the zenith. A view exactly level along +Y is undefined, and a view from below (looking up) comes out upside down, which `rig_check.py` reports as 180 degrees of roll. For a camera starting on another side, set `screen_up` to the horizontal direction it looks in at the start.

## Framing several objects

Aim at an empty that holds two Copy Location constraints, the first at influence 1 and the second at 0.5: the aim sits midway. For N objects use influences 1, 1/2, 1/3 ... 1/N in that order, which gives their average. Animate the influences to move attention.

## Loops

Orbits and cyclic paths loop exactly (render one frame short of the repeat). Noise does not repeat, so a shaken loop will jump. Either leave loops unshaken, or bake the shake to keys over the range and blend the last frames into the first.

## Changing frame rate

F-Curve Noise is defined in frames, so a 24 fps shake re-rendered at 60 fps runs 2.5 times faster. Rebuild from the spec with the new `fps` and frame ranges; scales are recomputed from frequencies.

Sub-frame evaluation (motion blur) samples the noise between frames, so rotation shake produces its own blur. Fast presets at long shutters soften the frame; that is physical, but check product text.

## Render farms and hand-off

Constraints, baked lens keys and F-Curve modifiers are native data: no Python or drivers need to run when the file is opened. To hand a camera to software that does not evaluate them, bake a copy:

```python
import riglib
baked = riglib.bake_camera(rig_camera, first_frame, last_frame)
```

The copy has no constraints and has location, rotation and lens keyed on every frame. Export that, then convert axes as the target requires (Blender is Z-up; glTF is Y-up, which the glTF exporter handles).

## Extending the builder

`riglib.build_spec` returns each rig's `camera`, `head`, `aim`, `focus`. Add bespoke keys or constraints to those after building, and keep the camera at zero local transform so shake and checks still apply. Rigs are looked up by name: `rig_check.py` measures roll on a parent ending `_head` and takes the aim point from the aiming constraint there; a head without one (locked or along the path) is judged on the subject alone.
