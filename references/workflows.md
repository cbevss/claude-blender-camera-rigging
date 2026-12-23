# Workflows

## Contents
- From shot description to spec
- Product orbit
- Push-in and truck on a rail
- Crane reveal
- Follow-path move
- Dolly zoom
- Rack focus
- Camera shake
- Multi-camera cut
- Rigging into an existing file
- Matching a real camera

## From shot description to spec

1. Name the subject and measure it (`obj.dimensions`, or the bounding box of its collection).
2. Fix the delivery: `resolution`, `fps`, crops. A vertical master goes in the spec as `"resolution": [1080, 1920]`; stills then render in that shape and `rig_check.py` judges it directly, without `--crop`.
3. Choose the lens by the look (perspective), then solve distance: `lens_calc.py frame --size WxH --focal F --fill k`. For a 9:16 crop from a 16:9 master the usable width is 31.6 % of the frame.
4. Convert the director's words into a rig and two end states. Write the states, not the path between them.
5. Give each rig its own name and frame range. Separate ranges (1-72, 101-172) keep stills and checks unambiguous.

## Product orbit

`pivot` at the subject's visual centre, `radius` from the framing distance, `height` above the pivot, `azimuth_deg` start and end. 0 is in front (camera on -Y).

- Choose the arc so the hero face stays readable: keep a label within about 40 degrees of square-on.
- Linear ease for a loop or a turntable feel; `ease` (sine in and out) for a move that begins and ends at rest. Peak speed under `ease` is 1.57 times the average, and that peak is what `rig_check` flags.
- `radius_end` and `height_end` make a spiral.
- Seamless 360: `azimuth_deg: [0, 360]`, `ease: linear`, frames `[1, N+1]`, render 1 to N. Frame N+1 equals frame 1, so it is not rendered twice.

## Push-in and truck on a rail

`start` and `end` are camera positions, height included.

- `look: aim` keeps the subject centred: a push-in with the head correcting.
- `look: locked` holds the heading taken from the start position. A move along the lens axis is a true push; a move across it is a truck with real parallax and the subject crossing frame. Check that the end framing still holds the subject.
- `ease_out` arrives softly from a cut already in motion; `ease_in` leaves into a cut.

## Crane reveal

`base` on the floor, `pivot_height`, `arm_length`, `swing_deg`, `elevation_deg`. Get the elevations from heights: `lens_calc.py crane --pivot 1.4 --arm 2.5 --heights 0.6 3.0`.

The boom moves the camera on an arc, so horizontal reach changes as it rises: at 2.5 m arm, -18.7 degrees reaches 2.37 m and 39.8 reaches 1.92 m. Check clearance at both ends and keep the middle in mind: the closest point to the subject is often mid-swing. `arm_length_end` telescopes. The head stays level by itself because Track To is evaluated in world space.

## Follow-path move

`points` become a Bezier with auto handles. Three to five points are enough; more make kinks. Put an extra point beyond each framed end position only if `progress` is trimmed to match (for example `[0.1, 0.9]`), which gives end tangents you control.

- `look: aim` flies round a subject.
- `look: path` looks along the tangent: fly-throughs. Add height to the points rather than pitching the head. `aim` is still required: it is the default focus point, and `rig_check.py` does not expect it in frame.
- Speed is even along arc length, but apparent speed still rises when the path passes close to the subject. Check `peak_pan_widths_per_s`.

## Dolly zoom

Set `dolly_zoom: true` on a dolly rig with `look: aim`. The builder keys `lens` on every frame as `f0 * distance / distance0`, using distance along the view axis. The keys do not follow later edits: retime or move the rig in the spec and rebuild. A driver would follow, and Blender evaluates simple driver expressions even with scripts disabled, but it needs a variable on the evaluated camera distance and does not survive export.

- Moving back and zooming in makes the background swell; moving in and zooming out makes it recede.
- The effect needs background with depth and verticals at several distances, or nothing appears to happen.
- Preview the end lens first: `lens_calc.py dolly-zoom --focal 35 --from 1.15 --to 2.4` gives 73 mm. Keep both ends inside the focal limits.
- Only objects on the aim point's plane keep their size exactly; the subject's own front-to-back depth will still breathe slightly.

## Rack focus

Two forms, chosen by what you give:

```json
"focus": [0.9, 2.2, 0.6], "focus_to": [0.03, -0.1, 0.6], "rack_frames": [37, 45]
"focus": "Cap",           "focus_to": "Badge",           "rack_frames": [37, 45]
```

Points move the focus empty between them. Object names give the empty two Copy Location constraints and animate the second's influence, so focus follows objects that are themselves moving. The focus distance is along the view axis, so racking between two objects at the same depth does nothing even when they are far apart sideways. Timing and aperture design belong to `cinematic-depth-of-field`.

## Camera shake

1. Approve the move without shake.
2. `shake_apply.py --preset handheld-calm --focal <lens> --plan` shows the rms in pixels.
3. Add `shake` to the spec, or run `shake_apply.py` on the file. `seed` changes the take; the same seed repeats it on any machine.
4. On lenses longer than about 50 mm set `match_focal_mm: 50`, which divides rotation so the frame moves as much as it would at 50 mm. Without it an 85 mm shot moves 1.7 times more on screen.
5. Re-run `rig_check.py`.

Preset movement at 50 mm, 1920 px wide (rms pixels, pitch / yaw, from `--plan`):

| Preset | rms px | Layers (Hz) | Feel |
|---|---|---|---|
| tripod-breathe | 0.9 / 0.9 | 0.8 | Keeps a locked frame from looking frozen |
| handheld-calm | 8.6 / 10.4 | 0.5, 2.0 | Steady operator |
| handheld-urgent | 21.9 / 26.4 | 0.9, 3.5 | Documentary chase |
| walking | 12.5 / 9.7 | 0.9, 1.9 | Vertical bob at step rate, side sway at half |
| vehicle | 5.2 / 2.7 | 1.2, 6.5 | Road rumble |
| impact | 51.2 / 37.2 | 6.5 | Use with `--frames A B --blend 0 N` |

The Camera Shakify add-on ships its own library of shake data if the presets do not convince. These presets are starting values chosen for effect, not measurements of operators. Physiological hand tremor is reported at 8 to 12 Hz, which 24 fps cannot sample cleanly and which reads as sensor noise; the presets stay below it and imitate the slower drift of a held camera.

Impact example: `shake_apply.py --preset impact --frames 48 62 --blend 0 12`.

## Multi-camera cut

1. One rig per shot, frame ranges in the timeline positions they will occupy.
2. `cuts` in the spec, or `bind_markers.py --cuts cuts.json` on an existing file.
3. Cut rules worth checking by eye: change the angle by at least 30 degrees or the shot size clearly, or the cut reads as a jump.
4. `rig_check.py` follows the markers and does not measure speed across a cut.
5. Render with `-a` (or `rig_build.py --animation`). To render one camera alone, delete the camera markers first.

## Rigging into an existing file

Open the `.blend` as Blender's positional argument. The builder adds collections named `RIG_<name>` and leaves everything else alone, but `build_spec` does set fps, the frame range, the active camera and, when given, the resolution from the spec, so match the spec to the file. Existing camera markers are replaced only when the spec has `cuts`; otherwise markers bound to a rebuilt rig are bound to its new camera.

To aim at a moving object, give `aim` as its name: the aim empty copies the object's location (its origin, so set the origin where the eye should go).

To rig an existing animated camera, do not add constraints to it. Parent a new head empty where the camera is, move the aim there, and copy the lens.

## Matching a real camera

1. Sensor: recording area for the shooting mode as `"sensor": [width_mm, height_mm]`, with `sensor_fit` HORIZONTAL if the footage is a width crop of it.
2. Focal length from lens metadata. A zoom's marked length is approximate; verify against a measured object with `lens_calc.py`.
3. Height and tilt from set measurements; reproduce tilt by aim height, or keep the head level and use `shift_y` if the real lens was shifted.
4. Lens distortion and solving from footage are tracking work and outside this skill.
