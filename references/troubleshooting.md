# Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| `AttributeError: 'Action' object has no attribute 'fcurves'` | Pre-5.0 script | Channelbag access, see `fundamentals.md` |
| Script failed but the job reports success | Blender exits 0 on Python errors | `--python-exit-code 1` before `--python` |
| Printed messages seem missing | In captured output Python prints can appear before Blender's header | Search the whole log |
| Camera object's `location` reads the same on every frame | Constraints do not write back | Read `matrix_world.translation` after `frame_set` |
| Values are stale after moving an empty from Python | Dependency graph not updated | `bpy.context.view_layer.update()` |
| Camera points away from the target | `TRACK_Z` instead of `TRACK_NEGATIVE_Z` | Change the track axis |
| Constraint icon red, no effect | Track and up axes equal | `-Z` and `Y` |
| Image rolls as the camera circles | Damped Track, or head parented under a tilted object with `use_target_z` | Track To, level parents |
| Sudden 180 degree spin | Passing the zenith or nadir | `screen_up` |
| Path camera jumps to a strange place | Carriage location or rotation not zero | Clear both |
| Path camera frozen at the start | `use_fixed_location` off with a static Evaluation Time, or `use_path` off | Fixed Position, key `offset_factor` |
| Move eases although keys were meant to be linear | New keys default to Bezier | Set `interpolation` on the key that starts the segment |
| Dolly zoom subject changes size | Aim point is not on the subject's front face, or lens limits clipped it | Put the aim on the plane that must hold |
| Shake has no effect | Curve has no keyframe; camera is constrained; modifier muted | Re-apply with `shake_apply.py` |
| Shake shifts the framing to one side | `ADD` blend | `REPLACE` |
| Two shaken channels move together | Same `phase` | Distinct whole numbers |
| Shake strobes | Scale below 1.8 | Lower frequency |
| Render uses another camera than the script set | Camera markers | Remove them or edit the cut list |
| A shot runs long into the next | Next shot's camera has `hide_render` | Enable it |
| Depth of field on the wrong thing | `focus_object` overrides `focus_distance`; distance is along the view axis | Check the focus empty's depth |
| Safe-area overlay disagrees with the delivery spec | Blender's defaults | Set the R 95 values, or the client's |
| Near geometry disappears | `clip_start` too large for a macro shot | Builder default is 0.05 m; lower it in `lens.clip_start` |
| Z-fighting on a small product | `clip_start` tiny with a huge `clip_end` | Tighten both around the set |
| `rig_check`: "no renderable geometry to measure" | The subject is an empty or a collection instance | Name the meshes, their parent or their collection |
| A spec field seems to do nothing | Older file with a key the builder does not know | `rig_build.py --check-only` lists unknown keys; prefix a comment key with `_` |
| Markers lost their cameras after deleting and rebuilding a rig by hand | Deleting a camera empties the marker | Rebuild with `rig_build.py`, which rebinds them, or rerun `bind_markers.py` |
| `rig_check` reports `occluded` by a transparent object | The ray test does not know materials | Accept with a note, or name the glass as part of the subject |
