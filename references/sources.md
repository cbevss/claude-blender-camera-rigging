# Sources

Pages opened for this skill. Behaviour was also confirmed by running Blender 5.3.1; where the manual and the program differed (Noise ranges, safe-area margins) the measured behaviour is documented.

| Source | URL | Version or date of the source | Used for | Checked |
|---|---|---|---|---|
| Blender manual: Track To constraint | https://docs.blender.org/manual/en/latest/animation/constraints/tracking/track_to.html | latest (5.x) | Axes, Target Z, overhead instability | 2026-12-22 |
| Blender manual: Damped Track constraint | https://docs.blender.org/manual/en/latest/animation/constraints/tracking/damped_track.html | latest (5.x) | Swing-only behaviour | 2026-12-22 |
| Blender manual: Locked Track constraint | https://docs.blender.org/manual/en/latest/animation/constraints/tracking/locked_track.html | latest (5.x) | Single-axis aiming | 2026-12-22 |
| Blender manual: Follow Path constraint | https://docs.blender.org/manual/en/latest/animation/constraints/relationship/follow_path.html | latest (5.x) | Offset semantics, owner offset, axes | 2026-12-22 |
| Blender manual: Constraints introduction | https://docs.blender.org/manual/en/latest/animation/constraints/introduction.html | latest (5.x) | Stack order, influence, visual transform | 2026-12-22 |
| Blender manual: F-Curve modifiers | https://docs.blender.org/manual/en/latest/editors/graph_editor/fcurves/modifiers.html | latest (5.x) | Noise settings, restricted range | 2026-12-22 |
| Blender manual: Cameras | https://docs.blender.org/manual/en/latest/render/cameras.html | latest (5.x) | Sensor fit, safe areas, guides | 2026-12-22 |
| Blender manual: Markers | https://docs.blender.org/manual/en/latest/animation/markers.html | latest (5.x) | Bind Camera to Markers | 2026-12-22 |
| Blender manual: Command line arguments | https://docs.blender.org/manual/en/latest/advanced/command_line/arguments.html | latest (5.x) | Exit code and factory-startup flags | 2026-12-22 |
| Python API: FModifierNoise | https://docs.blender.org/api/current/bpy.types.FModifierNoise.html | current | Property names and defaults | 2026-12-22 |
| Python API: FModifierNoise (4.5) | https://docs.blender.org/api/4.5/bpy.types.FModifierNoise.html | 4.5 | Presence of current noise properties | 2026-12-22 |
| Python API: FollowPathConstraint | https://docs.blender.org/api/current/bpy.types.FollowPathConstraint.html | current | Property names | 2026-12-22 |
| Python API: Camera | https://docs.blender.org/api/current/bpy.types.Camera.html | current | Lens, sensor, guide properties | 2026-12-22 |
| Python API: CameraDOFSettings | https://docs.blender.org/api/current/bpy.types.CameraDOFSettings.html | current | Focus object, f-stop | 2026-12-22 |
| Python API: TimelineMarker | https://docs.blender.org/api/current/bpy.types.TimelineMarker.html | current | Marker camera property | 2026-12-22 |
| Python API: bpy_extras.anim_utils | https://docs.blender.org/api/current/bpy_extras.anim_utils.html | current | Channelbag helpers | 2026-12-22 |
| Blender 4.4 Python API release notes | https://developer.blender.org/docs/release_notes/4.4/python_api/ | 4.4 | Slotted actions | 2026-12-22 |
| Blender 5.0 Python API release notes | https://developer.blender.org/docs/release_notes/5.0/python_api/ | 5.0 | Legacy Action API removal, EEVEE identifier | 2026-12-22 |
| Blender source: fmodifier.cc | https://projects.blender.org/blender/blender/raw/branch/main/source/blender/blenkernel/intern/fmodifier.cc | main branch | Noise formula and blend types | 2026-12-22 |
| Blender source: scene.cc | https://projects.blender.org/blender/blender/raw/branch/main/source/blender/blenkernel/intern/scene.cc | main branch | Camera selection from markers | 2026-12-22 |
| Blender source: camera.cc | https://projects.blender.org/blender/blender/raw/branch/main/source/blender/blenkernel/intern/camera.cc | main branch | Focus distance along the view axis | 2026-12-22 |
| Blender source: interface_draw.cc | https://projects.blender.org/blender/blender/raw/branch/main/source/blender/editors/interface/interface_draw.cc | main branch | How safe-area margins are drawn | 2026-12-22 |
| EBU R 95, Safe areas for 16:9 television production | https://tech.ebu.ch/docs/r/r095.pdf | version 1.1, June 2017 | Action 3.5 %, graphics 5 % | 2026-12-22 |
| RED: Panning speed best practices | https://www.red.com/red-101/camera-panning-speed | undated page | Seven-second pan guideline | 2026-12-22 |
| Wikipedia: Angle of view | https://en.wikipedia.org/wiki/Angle_of_view_(photography) | accessed revision | Field-of-view formula | 2026-12-22 |
| Wikipedia: Dolly zoom | https://en.wikipedia.org/wiki/Dolly_zoom | accessed revision | Effect and direction of travel | 2026-12-22 |
| Wikipedia: Super 35 | https://en.wikipedia.org/wiki/Super_35 | accessed revision | 4-perf aperture size | 2026-12-22 |
| Wikipedia: Physiologic tremor | https://en.wikipedia.org/wiki/Physiologic_tremor | accessed revision | 8 to 12 Hz tremor band | 2026-12-22 |
| Python API: bpy_extras.anim_utils (4.5) | https://docs.blender.org/api/4.5/bpy_extras.anim_utils.html | 4.5 | Channelbag helper is absent before 5.0 | 2026-12-22 |
| Blender 4.4 animation and rigging release notes | https://developer.blender.org/docs/release_notes/4.4/animation_rigging/ | 4.4 | New Noise algorithm, legacy checkbox | 2026-12-22 |
| Blender manual: Drivers panel | https://docs.blender.org/manual/en/latest/animation/drivers/drivers_panel.html | latest (5.x) | Simple expressions run with scripts disabled | 2026-12-22 |
| Camera Shakify add-on | https://github.com/EatTheFuture/camera_shakify | repository, pushed February 2026 | Alternative shake library | 2026-12-22 |
| Blender Extensions: Add Camera Rigs | https://extensions.blender.org/add-ons/add-camera-rigs/ | accessed page | Alternative: bone-based dolly and crane rigs | 2026-12-22 |
