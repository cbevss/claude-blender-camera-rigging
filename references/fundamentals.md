# Fundamentals

## Contents
- Evaluation order
- Aiming constraints
- Follow Path
- Lens, sensor and fit
- Focus
- Animation data since Blender 4.4
- Noise modifier
- Timeline markers
- Framing guides

Numbers marked "measured" were obtained by running Blender 5.3.1; see `compatibility.md`.

## Evaluation order

For one object: keyed transform, plus delta transform, placed by the parent, then the constraint stack from top to bottom. Consequences:

- A constraint that sets rotation (Track To, Damped Track) discards the object's own rotation and delta rotation. Delta location survives, and the constraint re-aims from the new position.
- A child is evaluated after its parent is complete, so a child of an aimed empty inherits the aim and can add its own rotation on top. This is why the camera is a child of the head.
- Stack order matters: Follow Path or Copy Location first (where am I), aiming last (where do I look). An aim evaluated before the move points from the old position.

`object.matrix_world` holds the evaluated result after `scene.frame_set()` or `view_layer.update()`. `object.location` does not change when a constraint moves the object.

## Aiming constraints

A Blender camera looks down its local -Z with local +Y up.

| Constraint | Settings | Behaviour | Use for |
|---|---|---|---|
| Track To | `track_axis='TRACK_NEGATIVE_Z'`, `up_axis='UP_Y'` | Points and then rolls so Y is as close to world Z as possible | Almost every camera |
| Track To with `use_target_z` | plus aim empty's Z set to the wanted screen-up | Up vector comes from the target | Overhead and under-slung shots |
| Damped Track | `track_axis='TRACK_NEGATIVE_Z'` | Shortest swing from the rest orientation; no up vector | Stabilising a direction where roll is irrelevant |
| Locked Track | a lock axis | Rotates about one axis only | Pan-only or tilt-only heads |

Measured: a camera resting level and facing +Y, Damped-Tracked at a target 19.3 degrees below it, showed 0 degrees of roll at azimuth 0, 8.1 at 45, 19.3 at 90 (roll equals the downward angle there) and 180, upside down, at azimuth 180. Track To showed 0 at all four.

Track To becomes undefined when the view is parallel to the up vector. Measured with the camera 1 mm either side of straight overhead at 5 m: the image's up direction pointed to +Y, -X, -Y and +X in turn, a full spin from 2 mm of travel.

## Follow Path

| Property | Meaning |
|---|---|
| `use_fixed_location` | Position is `offset_factor`, 0 to 1 along the curve. Animate this |
| `offset_factor` | Fraction of arc length. Outside 0..1 it extrapolates past an open end and wraps on a cyclic spline |
| `offset` | In frames, subtracted from the curve's Evaluation Time; used when Fixed Position is off |
| `use_curve_follow`, `forward_axis`, `up_axis` | Rotate with the tangent. For a camera: `TRACK_NEGATIVE_Z`, `UP_Y` |
| `Curve.use_path` | Must be on. Off, the owner stays at its own location (measured) |
| `Curve.path_duration` | Frames that Evaluation Time counts over, default 100 |

The owner's world transform is added as an offset to the path position, so the carriage sits at the origin.

Arc length, measured on an uneven three-point Bezier sampled at 101 offsets: the step length varied by under 0.6 % at `resolution_u=12` and under 0.02 % at 64 and 256. The builder uses 64.

Fixed Position off: `eval_time` is static until animated (the UI's Animate Path button does this). Keying `eval_time` from 0 to `path_duration` is equivalent, but two cameras sharing a curve then share timing.

## Lens, sensor and fit

With sensor dimension `d` (mm), focal length `f` (mm) and `N` pixels along the fitted axis:

```text
focal length in pixels   F = f / d * N
field of view            fov = 2 * atan(pixels_along_axis / (2 * F))
distance to frame size S filling a fraction k of N pixels:   D = S * F / (k * N)
```

`sensor_fit`:

| Value | Dimension used | Mapped to |
|---|---|---|
| AUTO (default) | `sensor_width` | the longer side of the output |
| HORIZONTAL | `sensor_width` | width |
| VERTICAL | `sensor_height` | height |

Measured with 50 mm on 36 x 24:

| Output | AUTO h x v | HORIZONTAL h x v | VERTICAL h x v |
|---|---|---|---|
| 1920x1080 | 39.6 x 22.9 | 39.6 x 22.9 | 46.2 x 27.0 |
| 1080x1920 | 22.9 x 39.6 | 39.6 x 65.2 | 15.4 x 27.0 |

`Camera.angle_x` and `angle_y` come from sensor width and height alone and ignore the render aspect. Do not use them for framing; use `data.view_frame(scene=scene)` or `lens_calc.py`.

`shift_x` and `shift_y` are in units of the fitted (longer, under AUTO) dimension: `shift_y = 0.1` moves a centred point down by 0.178 of the frame height at 16:9 and 0.1 at 9:16. Shift recomposes without tilting, so verticals stay parallel: the product-photography answer to a camera that must be high and keep a bottle's sides straight.

Sensor presets in `rigmath.SENSORS`: full frame 36 x 24, Super 35 4-perf film 24.89 x 18.66, Canon APS-C 22.2 x 14.8, Micro Four Thirds 17.3 x 13. To match live footage use the recording area from the camera's data sheet for the mode that was shot, not the marketing format name: `"sensor": [27.99, 19.22]` in a spec, `--sensor 27.99x19.22` in `lens_calc.py`.

## Focus

`camera.data.dof.focus_object` overrides `focus_distance`. Blender's source computes the distance as the offset to the object **projected on the view axis**, so the focus plane is perpendicular to the lens axis and an object off to the side is at less than its straight-line distance. `use_dof` enables blur; `aperture_fstop` sets its size.

## Animation data since Blender 4.4

An Action holds slots; each animated data-block is bound to one slot; F-Curves live in a channelbag inside a strip inside a layer. `action.fcurves` was removed in 5.0.

```python
ad = obj.animation_data
for layer in ad.action.layers:
    for strip in layer.strips:
        bag = strip.channelbag(ad.action_slot)      # None if this strip has nothing for the slot
        if bag:
            curve = bag.fcurves.find("delta_location", index=2)
```

`anim_utils.action_get_channelbag_for_slot(action, slot)` from `bpy_extras` does the same walk on 5.x; the 4.4 and 4.5 API references do not list it, so the scripts here walk the layers themselves. `obj.keyframe_insert()` creates action, slot and curve for you. Camera lens keys belong to the camera data (`obj.data.keyframe_insert("lens")`), which has its own animation data and slot.

## Noise modifier

`fcurve.modifiers.new('NOISE')`. Properties: `scale` (frames), `strength`, `phase` (seed), `offset` (delays the noise by that many frames), `depth`, `roughness`, `lacunarity`, `blend_type`, `use_legacy_noise`, `use_restricted_range`, `frame_start`, `frame_end`, `blend_in`, `blend_out`, `use_influence`, `influence`.

With `use_legacy_noise=False`, Blender's source evaluates Perlin fBm at `((frame - offset) / scale + 0.618, phase)` and combines:

```text
REPLACE   value + (noise - 0.5) * strength     centred on the existing value
ADD       value + noise * strength             mean rises by strength / 2
SUBTRACT  value - noise * strength
MULTIPLY  value * noise * strength
```

Measured at depth 0, strength 1 and whole-number phases: range -0.33 to +0.33, rms 0.126, spectral centroid 0.537 / scale cycles per frame, 95 % of the energy below 0.91 / scale.

```text
Scale    = 0.537 * fps / frequency_hz
Strength = rms_wanted / 0.126
Scale    >= 1.82     or part of the spectrum passes 0.5 cycles per frame and strobes
```

Use whole-number phases, or this calibration does not hold: at phase 25.5 the same modifier gave rms 0.185 and a range of -0.5 to +0.5, 1.5 times the movement.

The legacy noise is wider (range -0.5 to +0.5, rms 0.16 to 0.20 over eight phases), so strengths do not transfer between the two.

Depth adds octaves and lowers the overall size. At roughness 0.5: rms 0.126, 0.094, 0.083, 0.078 for depth 0 to 3, while the 95 % frequency rises from 0.91 to 1.82 / scale. Stacking two depth-0 modifiers at chosen frequencies is more controllable than raising depth; stacked REPLACE modifiers simply add (measured to 1e-7).

`phase` is a second noise coordinate, so it varies smoothly: correlation is 0.70 at a difference of 0.25 and 0.30 at 0.5, and within 0.14 of zero from 1 upwards. Give every channel its own whole number, for independence and for the calibration above.

Restricted range returns the unmodified curve outside `frame_start..frame_end`; `blend_in` and `blend_out` fade inside it.

## Timeline markers

`marker = scene.timeline_markers.new(name, frame=f); marker.camera = cam`. On frame change Blender sets `scene.camera` to the latest camera marker at or before the frame. From the source and confirmed by running:

- Before the first camera marker, the leftmost one is used.
- Markers without a camera are ignored.
- A marker whose camera has `hide_render` set is skipped, so disabling a camera silently extends the previous shot.
- Two camera markers on one frame: the one earlier in the list wins.
- A script that sets `scene.camera` and then renders a frame still gets the marker's camera.

Resolution, fps, motion blur and samples are scene settings; a marker switches the camera only.

## Framing guides

Viewport only, never rendered: `camera.data.show_composition_thirds` (also `_center`, `_golden`, `_center_diagonal`), `show_safe_areas`, `show_safe_center`, `show_passepartout`, `passepartout_alpha`. Margins are scene-wide in `scene.safe_areas`.

Blender draws each margin as `value * half_frame`. So the default title (0.10, 0.05) is 5 % from left and right but 2.5 % from top and bottom, and action (0.035, 0.035) is 1.75 %. EBU R 95 asks for 3.5 % (action) and 5 % (graphics) on all four edges: title (0.10, 0.10), action (0.07, 0.07). To burn guides into a review image use `contact_sheet.py --guides`.
