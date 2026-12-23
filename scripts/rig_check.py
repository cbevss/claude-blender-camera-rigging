"""Measure every frame of a rigged shot and fail it against numeric limits.

    blender -b -t 4 shot.blend --python-exit-code 1 --python rig_check.py -- --subject Product --report check.json
    python rig_check.py --samples samples.json            (re-judge saved samples without Blender)

Checks: horizon roll, pan speed in frame widths per second, aim point and subject inside frame and
inside optional centre crops, clearance from geometry, line of sight to the aim point, focal length.
Pan speed and focal length are warnings; the rest are errors. Roll is measured on the rig head, so
intended camera shake is not counted. Exit code: 0 pass (warnings allowed), 2 an error, 1 could not run.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import rigmath  # noqa: E402


def parse_args(argv: list[str]):
    p = argparse.ArgumentParser(prog="rig_check.py", description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--subject", action="append", default=[],
                   help="object (with its children) or collection that must stay in frame; repeatable")
    p.add_argument("--camera", help="check only this camera instead of following markers")
    p.add_argument("--frames", type=int, nargs=2, metavar=("FIRST", "LAST"))
    p.add_argument("--crop", action="append", default=[], help="delivery crop to protect, e.g. 9:16; repeatable")
    p.add_argument("--limits", type=Path, help="JSON overriding the limits (templates/rig-limits.json)")
    p.add_argument("--report", type=Path, help="write issues and samples as JSON")
    p.add_argument("--strict", action="store_true", help="exit 2 on warnings too")
    p.add_argument("--samples", type=Path, help="judge a saved report's samples without Blender")
    return p.parse_args(argv)


def script_args() -> list[str]:
    if "--" in sys.argv:
        return sys.argv[sys.argv.index("--") + 1:]
    return [] if "bpy" in sys.modules else sys.argv[1:]


SOLID = {"MESH", "CURVE", "FONT", "SURFACE", "META"}


def aspect(text: str) -> float:
    w, _, h = text.partition(":")
    return float(w) / float(h or 1)


def first_hit(scene, depsgraph, origin, target) -> str | None:
    """Name of the first rendered object between origin and target; viewport-only objects are passed through."""
    offset = target - origin
    direction, left = offset.normalized(), offset.length
    for _ in range(100):
        hit, location, _, _, obj, _ = scene.ray_cast(depsgraph, origin, direction, distance=left)
        if not hit:
            return None
        if not obj.hide_render:
            return obj.name
        step = (location - origin).length + 1e-4
        origin, left = origin + direction * step, left - step
        if left <= 0:
            return None
    return None


def measure(args) -> tuple[list[dict], float]:
    """Run inside Blender: one sample per frame."""
    import bpy
    from bpy_extras.object_utils import world_to_camera_view
    from mathutils import Vector

    scene = bpy.context.scene
    subjects = []
    for name in args.subject:
        if name in bpy.data.objects:
            found = [bpy.data.objects[name], *bpy.data.objects[name].children_recursive]
        elif name in bpy.data.collections:
            found = list(bpy.data.collections[name].all_objects)
        else:
            raise ValueError(f"no object or collection named {name!r}")
        found = [o for o in found if o.type in SOLID and not o.hide_render and o.name in bpy.context.view_layer.objects]
        if not found:  # an empty or a collection instance: measuring nothing would look like a pass
            raise ValueError(f"{name!r} has no renderable geometry to measure; name the mesh objects or their collection")
        subjects.extend(found)
    subject_names = {o.name for o in subjects}
    first, last = args.frames or (scene.frame_start, scene.frame_end)
    fps = scene.render.fps / scene.render.fps_base
    render = scene.render
    frame_aspect = (render.resolution_x * render.pixel_aspect_x) / (render.resolution_y * render.pixel_aspect_y)
    keep, keep_camera = scene.frame_current, scene.camera
    samples, previous = [], None
    for frame in range(first, last + 1):
        scene.frame_set(frame)
        cam = bpy.data.objects[args.camera] if args.camera else scene.camera
        if cam is None:
            raise ValueError("the scene has no active camera")
        depsgraph = bpy.context.evaluated_depsgraph_get()
        cam_eval = cam.evaluated_get(depsgraph)
        matrix = cam_eval.matrix_world
        origin = matrix.translation.copy()
        forward = -matrix.col[2].xyz.normalized()
        frame_points = cam_eval.data.view_frame(scene=scene)
        half_width = (max(v.x for v in frame_points) - min(v.x for v in frame_points)) / 2
        hfov = 2 * math.atan(half_width / -frame_points[0].z)
        level = cam.parent if cam.parent and cam.parent.name.endswith("_head") else cam
        level_matrix = level.evaluated_get(depsgraph).matrix_world
        sample = {"frame": frame, "camera": cam.name, "focal_mm": cam_eval.data.lens,
                  "position": [round(v, 5) for v in origin]}
        # Within 5 degrees of straight up or down there is no horizon to be level with.
        if abs(level_matrix.col[2].xyz.normalized().z) < math.cos(math.radians(5)):
            sample["roll_deg"] = math.degrees(math.atan2(level_matrix.col[0].xyz.normalized().z,
                                                         level_matrix.col[1].xyz.normalized().z))
        # A cut is not a pan, so speed is only measured between frames of the same camera.
        if previous and previous[0] == cam.name:
            turn = previous[1].angle(forward, 0.0)
            sample["pan_widths_per_s"] = turn / hfov * fps
            sample["speed_m_per_s"] = (origin - previous[2]).length * fps
        previous = (cam.name, forward.copy(), origin)

        def project(point):
            return world_to_camera_view(scene, cam_eval, point)

        corners = []
        for obj in subjects:
            ev = obj.evaluated_get(depsgraph)
            corners += [ev.matrix_world @ Vector(c) for c in ev.bound_box]
        if corners:
            seen = [project(c) for c in corners]
            if any(c.z <= 0 for c in seen):
                sample["subject_box"] = None
            else:
                sample["subject_box"] = [min(c.x for c in seen), min(c.y for c in seen),
                                         max(c.x for c in seen), max(c.y for c in seen)]
        # Only an aimed head is meant to hold its aim point in frame; locked and along-path heads are not.
        aim = next((c.target for c in level.constraints if c.type in ("TRACK_TO", "DAMPED_TRACK") and c.target and not c.mute), None)
        if aim is not None:
            target = aim.evaluated_get(depsgraph).matrix_world.translation
            sample["aim_ndc"] = list(project(target))
        elif corners:
            target = sum(corners, Vector()) / len(corners)
        if corners:  # without a subject there is no telling an obstruction from the product itself
            blocker = first_hit(scene, depsgraph, origin, target)
            if blocker and blocker not in subject_names:
                sample["occluded_by"] = blocker
        nearest = None
        for ev in depsgraph.objects:  # evaluated objects of this view layer, so excluded collections are left out
            if ev.type != "MESH" or ev.hide_render:
                continue
            found, location, _, _ = ev.closest_point_on_mesh(ev.matrix_world.inverted_safe() @ origin)
            if found:
                distance = (ev.matrix_world @ location - origin).length
                nearest = distance if nearest is None else min(nearest, distance)
        sample["clearance_m"] = nearest
        samples.append(sample)
    scene.frame_set(keep)
    scene.camera = keep_camera
    return samples, frame_aspect


def main() -> int:
    args = parse_args(script_args())
    try:
        limits = json.loads(args.limits.read_text(encoding="utf-8")) if args.limits else {}
        unknown = set(limits) - set(rigmath.DEFAULT_LIMITS)
        if unknown:
            raise ValueError(f"unknown limit(s): {', '.join(sorted(unknown))}")
        crops = [aspect(c) for c in args.crop]
        if args.samples:
            saved = json.loads(args.samples.read_text(encoding="utf-8"))
            samples, frame_aspect = saved["samples"], saved["frame_aspect"]
        else:
            try:
                import bpy  # noqa: F401
            except ImportError:
                print("rig_check: measuring needs Blender; use --samples outside it", file=sys.stderr)
                return 1
            samples, frame_aspect = measure(args)
    except (OSError, ValueError, KeyError) as problem:
        print(f"rig_check: {problem}", file=sys.stderr)
        return 1
    issues = rigmath.evaluate_samples(samples, limits, frame_aspect, crops)
    peak = max((s.get("pan_widths_per_s", 0.0) for s in samples), default=0.0)
    report = {"frames_checked": len(samples), "frame_aspect": frame_aspect, "peak_pan_widths_per_s": round(peak, 4),
              "peak_speed_m_per_s": round(max((s.get("speed_m_per_s", 0.0) for s in samples), default=0.0), 3),
              "issues": issues, "samples": samples}
    if args.report:
        args.report.resolve().parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps(report, indent=1) + "\n", encoding="utf-8")
    if not args.samples and not args.subject:
        print("rig_check: note: no --subject given, so framing, crops and line of sight were not checked")
    for item in issues:
        print(f"rig_check: {item['severity']}: {item['camera']}: {item['check']} on {item['frames']} frame(s) "
              f"{item['first']}-{item['last']}, e.g. {item['example']}")
    print(f"rig_check: {len(samples)} frames, {len(issues)} issue(s), peak pan {peak:.3f} widths/s")
    return 2 if any(args.strict or i["severity"] == "error" for i in issues) else 0


if __name__ == "__main__":
    code = main()
    if code:
        # --python-exit-code only covers exceptions, so exit explicitly to hand the code to the caller.
        sys.exit(code)
