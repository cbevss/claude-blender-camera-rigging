"""Run inside Blender by test_blender.py: confirms the behaviour the skill depends on.

Usage: blender -b --python-exit-code 1 --python blender_checks.py -- --out results.json
"""
import json
import math
import sys
from pathlib import Path

import bpy

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import rig_check  # noqa: E402
import riglib  # noqa: E402
import rigmath  # noqa: E402

out = Path(sys.argv[sys.argv.index("--out") + 1])
scene = bpy.context.scene
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj)
results = {"version": bpy.app.version_string}

spec = json.loads((ROOT / "templates" / "rig-spec.json").read_text(encoding="utf-8"))
built = riglib.build_spec(spec)
first_count = len(bpy.data.objects)
built = riglib.build_spec(spec)
results["objects_after_rebuild_unchanged"] = len(bpy.data.objects) == first_count


def world(obj):
    return obj.matrix_world.translation.copy()


def at(frame):
    scene.frame_set(frame)


# Each rig puts its camera where the pure maths says it should.
errors = {}
hero, jib = spec["rigs"][0], spec["rigs"][2]
at(1)
expected = rigmath.orbit_position(hero["pivot"], hero["radius"], hero["height"], hero["azimuth_deg"][0])
errors["orbit"] = math.dist(world(built["hero"]["camera"]), expected)
at(jib["frames"][1])
expected = rigmath.crane_tip(jib["base"], jib["pivot_height"], jib["arm_length_end"],
                             jib["swing_deg"][1], jib["elevation_deg"][1])
errors["crane"] = math.dist(world(built["jib"]["camera"]), expected)
at(spec["rigs"][1]["frames"][1])
errors["dolly"] = math.dist(world(built["push"]["camera"]), spec["rigs"][1]["end"])
at(spec["rigs"][3]["frames"][0])
errors["path"] = math.dist(world(built["sweep"]["camera"]), spec["rigs"][3]["points"][0])
results["position_error_m"] = errors

# Aim: the view axis of a tracked, unshaken camera passes through its aim point, level.
cam, aim = built["hero"]["camera"], built["hero"]["aim"]
worst_angle = worst_roll = 0.0
for frame in range(1, 101, 9):
    at(frame)
    forward = -cam.matrix_world.col[2].xyz.normalized()
    worst_angle = max(worst_angle, math.degrees(forward.angle(world(aim) - world(cam))))
    worst_roll = max(worst_roll, abs(math.degrees(math.asin(cam.matrix_world.col[0].xyz.normalized().z))))
results["aim_error_deg"], results["roll_deg"] = worst_angle, worst_roll

# Locked dolly keeps one heading.
headings = []
for frame in (101, 130, 160):
    at(frame)
    headings.append(-built["push"]["camera"].matrix_world.col[2].xyz.normalized())
results["locked_heading_change_deg"] = math.degrees(headings[0].angle(headings[-1]))

# Markers pick the camera named in the cut list on every frame.
used = riglib.active_cameras(161, 300)
results["marker_mismatches"] = sum(
    name != ("RIG_jib_cam" if frame <= 220 else "RIG_sweep_cam") for frame, name in enumerate(used, 161))

# Shake is deterministic, centred, and close to the planned size.
shaken = built["sweep"]["camera"]
curve = riglib.fcurve(shaken, "delta_rotation_euler", 1)
values = [curve.evaluate(1 + i * 0.73) for i in range(6000)]
mean = sum(values) / len(values)
rms = (sum((v - mean) ** 2 for v in values) / len(values)) ** 0.5
planned = math.radians(rigmath.SHAKE_PRESETS["tripod-breathe"][0][1][1])
results["shake_rms_ratio"], results["shake_mean_ratio"] = rms / planned, abs(mean) / planned
at(250)
results["shake_applied"] = abs(shaken.delta_rotation_euler.y - curve.evaluate(250)) < 1e-6
riglib.clear_shake(shaken)
results["shake_cleared"] = len(curve.modifiers) == 0

# Dolly zoom holds focal length proportional to distance.
zoom = {"rigs": [{"name": "z", "type": "dolly", "frames": [1, 20], "aim": [0, 0, 0], "dolly_zoom": True,
                  "start": [0, -2, 0], "end": [0, -5, 0], "lens": {"focal_mm": 35}}]}
camera = riglib.build_spec(zoom)["z"]["camera"]
ratios = []
for frame in (1, 7, 14, 20):
    at(frame)
    ratios.append(camera.data.lens / abs(world(camera).y))
results["dolly_zoom_spread"] = max(ratios) - min(ratios)

# Passing over the zenith: screen_up keeps the roll where a world-Z up vector would flip it.
over = {"rigs": [{"name": "top", "type": "path", "frames": [1, 21], "aim": [0, 0, 0], "screen_up": [0, 1, 0],
                  "points": [[-0.05, 0, 2], [0.05, 0, 2]]}]}
camera = riglib.build_spec(over)["top"]["camera"]
ups = []
for frame in (1, 11, 21):
    at(frame)
    ups.append(camera.matrix_world.col[1].xyz.normalized())
results["overhead_up_change_deg"] = max(math.degrees(ups[0].angle(u)) for u in ups)

# A baked copy matches the rig without constraints, shake included.
built = riglib.build_spec(spec)
source = built["sweep"]["camera"]
baked = riglib.bake_camera(source, 221, 260)
worst = 0.0
for frame in (221, 233, 260):
    at(frame)
    worst = max(worst, max(abs(a - b) for ra, rb in zip(source.matrix_world, baked.matrix_world)
                           for a, b in zip(ra, rb)))
results["bake_matrix_error"], results["bake_constraints"] = worst, len(baked.constraints)

# Aim at a named object and rack focus between two named objects.
for name, x in (("Near", -0.5), ("Far", 0.5)):
    empty = bpy.data.objects.new(name, None)
    scene.collection.objects.link(empty)
    empty.location = (x, x, 0)
named = {"rigs": [{"name": "n", "type": "orbit", "frames": [1, 30], "pivot": [0, 0, 0], "radius": 2,
                   "azimuth_deg": [0, 10], "aim": "Near", "focus": "Near", "focus_to": "Far",
                   "rack_frames": [10, 20], "fstop": 2.0}]}
focus = riglib.build_spec(named)["n"]["focus"]
positions = []
for frame in (1, 15, 30):
    at(frame)
    positions.append(focus.matrix_world.translation.x)
results["rack_x"] = positions

# screen_up +Y is upright looking down from -Y and inverted looking up, as documented.
tilted = {"rigs": [{"name": "s", "type": "path", "frames": [1, 2], "aim": [0, 0, 0], "screen_up": [0, 1, 0],
                    "points": [[0, -2, 1], [0, -2, -1]]}]}
camera = riglib.build_spec(tilted)["s"]["camera"]
up_z = []
for frame in (1, 2):
    at(frame)
    up_z.append(camera.matrix_world.col[1].z)
results["screen_up_z"] = up_z

# Blender's AUTO sensor fit on a portrait frame.
scene.render.resolution_x, scene.render.resolution_y = 1080, 1920
camera.data.lens, camera.data.sensor_fit = 35, "AUTO"
corners = camera.data.view_frame(scene=scene)
width = max(v.x for v in corners) - min(v.x for v in corners)
results["portrait_hfov_error_deg"] = abs(
    math.degrees(2 * math.atan(width / 2 / -corners[0].z)) - rigmath.fov_deg(35, 1080, 1920)[0])

# Rebuilding a rig keeps the markers that were bound to its old camera.
for marker in list(scene.timeline_markers):
    scene.timeline_markers.remove(marker)
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj)
pair = {"resolution": [1080, 1920], "rigs": [
    {"name": "p1", "type": "dolly", "frames": [1, 12], "start": [0, -3, 0], "end": [0, -2.5, 0], "aim": [0, 0, 0]},
    {"name": "p2", "type": "path", "look": "path", "frames": [13, 24], "aim": [0, 0, 0],
     "points": [[-3, -2, 0.5], [0, -2, 0.5], [3, -2, 0.5]]}]}
built = riglib.build_spec(pair)
riglib.bind_markers([{"camera": "p1", "start": 1, "end": 12}, {"camera": "p2", "start": 13, "end": 24}],
                    {name: item["camera"] for name, item in built.items()})
riglib.build_spec(pair)
results["markers_after_rebuild"] = [m.camera.name if m.camera else None
                                    for m in sorted(scene.timeline_markers, key=lambda m: m.frame)]
results["resolution"] = [scene.render.resolution_x, scene.render.resolution_y]


def box(name, half, location, parent=None):
    points = [(x, y, z) for x in (-half, half) for y in (-half, half) for z in (-half, half)]
    faces = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    data = bpy.data.meshes.new(name)
    data.from_pydata(points, [], faces)
    obj = bpy.data.objects.new(name, data)
    scene.collection.objects.link(obj)
    obj.location, obj.parent = location, parent
    return obj


def check(*argv):
    """Names of the errors rig_check reports."""
    samples, aspect = rig_check.measure(rig_check.parse_args(list(argv)))
    return sorted({i["check"] for i in rigmath.evaluate_samples(samples, None, aspect) if i["severity"] == "error"})


group = bpy.data.objects.new("Group", None)
scene.collection.objects.link(group)
box("Shell", 0.1, (0, 0, 0), group)
unused = bpy.data.collections.new("Unused")
scene.collection.children.link(unused)
unused.objects.link(bpy.data.objects.new("UnusedMesh", bpy.data.meshes["Shell"]))
bpy.context.view_layer.layer_collection.children["Unused"].exclude = True
riglib.settle()
shot = ("--camera", "RIG_p1_cam", "--frames", "1", "12", "--subject", "Group")
results["check_parent_subject"] = check(*shot)
results["check_without_subject"] = check("--camera", "RIG_p1_cam", "--frames", "1", "12")
results["check_along_path"] = check("--camera", "RIG_p2_cam", "--frames", "13", "24")
guide = box("Guide", 0.05, (0, -1.0, 0))
guide.hide_render = True
riglib.settle()
results["check_guide_only"] = check(*shot)
box("Post", 0.05, (0, -0.5, 0))
riglib.settle()
results["check_post_behind_guide"] = check(*shot)
group.location.x = 0.6
riglib.settle()
results["check_moved_subject"] = check(*shot)
try:
    check("--subject", "RIG_p1_aim")
    results["check_empty_subject"] = "accepted"
except ValueError as problem:
    results["check_empty_subject"] = str(problem)

out.write_text(json.dumps(results, indent=2), encoding="utf-8")
