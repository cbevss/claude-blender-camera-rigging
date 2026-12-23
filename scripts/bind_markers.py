"""Bind cameras to timeline markers from a cut list, then verify which camera each frame uses.

    blender -b -t 4 shot.blend --python-exit-code 1 --python bind_markers.py -- --cuts cuts.json --save cut.blend
    python bind_markers.py --cuts cuts.json --check-only

cuts.json: {"min_shot_frames": 12, "cuts": [{"name": "wide", "camera": "RIG_wide_cam", "start": 1, "end": 36}]}
Frames are inclusive and must run without gaps or overlaps. Exit code 1 on any error.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import rigmath  # noqa: E402


def parse_args(argv: list[str]):
    p = argparse.ArgumentParser(prog="bind_markers.py", description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--cuts", required=True, type=Path, help="cut list JSON")
    p.add_argument("--save", type=Path, help="write the .blend here")
    p.add_argument("--report", type=Path, help="write the verification as JSON")
    p.add_argument("--check-only", action="store_true", help="validate the cut list without Blender")
    return p.parse_args(argv)


def script_args() -> list[str]:
    if "--" in sys.argv:
        return sys.argv[sys.argv.index("--") + 1:]
    return [] if "bpy" in sys.modules else sys.argv[1:]


def main() -> int:
    args = parse_args(script_args())
    try:
        data = json.loads(args.cuts.read_text(encoding="utf-8"))
        cuts = data["cuts"]
    except (OSError, ValueError, KeyError, TypeError) as problem:
        print(f"bind_markers: cannot read a 'cuts' list from {args.cuts}: {problem!r}", file=sys.stderr)
        return 1
    cameras = None
    bpy = None
    if not args.check_only:
        try:
            import bpy
        except ImportError:
            print("bind_markers: binding needs Blender; use --check-only outside it", file=sys.stderr)
            return 1
        cameras = {o.name for o in bpy.data.objects if o.type == "CAMERA"}
    errors, warnings = rigmath.validate_cuts(cuts, cameras, data.get("min_shot_frames", 12))
    for line in warnings:
        print(f"bind_markers: warning: {line}")
    if errors:
        for line in errors:
            print(f"bind_markers: {line}", file=sys.stderr)
        return 1
    if args.check_only:
        print(f"cut list is valid: {len(cuts)} shot(s)")
        return 0

    import riglib
    hidden = sorted({c["camera"] for c in cuts if bpy.data.objects[c["camera"]].hide_render})
    if hidden:
        print(f"bind_markers: cameras disabled for rendering are skipped by Blender: {hidden}", file=sys.stderr)
        return 1
    riglib.bind_markers(cuts, {c["camera"]: bpy.data.objects[c["camera"]] for c in cuts})
    scene = bpy.context.scene
    used = riglib.active_cameras(scene.frame_start, scene.frame_end)
    wrong = []
    for cut in cuts:
        for frame in range(cut["start"], cut["end"] + 1):
            if used[frame - scene.frame_start] != cut["camera"]:
                wrong.append(frame)
    report = {"frames": [scene.frame_start, scene.frame_end], "shots": cuts,
              "frames_with_wrong_camera": sorted(wrong)}
    if args.report:
        args.report.resolve().parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    if wrong:
        print(f"bind_markers: {len(wrong)} frame(s) use the wrong camera, first {min(wrong)}", file=sys.stderr)
        return 1
    if args.save:
        bpy.ops.wm.save_as_mainfile(filepath=str(args.save.resolve()), compress=True)
    print(f"bind_markers: {len(cuts)} shot(s) bound, every frame verified")
    return 0


if __name__ == "__main__":
    code = main()
    if code:
        sys.exit(code)
