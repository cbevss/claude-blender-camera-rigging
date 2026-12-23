"""Add, replace or remove noise-modifier camera shake on a camera in a .blend file.

    blender -b -t 4 shot.blend --python-exit-code 1 --python shake_apply.py -- --camera RIG_a_cam --preset handheld-calm --save shaken.blend
    python shake_apply.py --preset handheld-calm --fps 24 --focal 85 --width 1920 --plan

--plan needs no Blender: it prints the modifier settings and the expected on-screen movement.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import rigmath  # noqa: E402


def parse_args(argv: list[str]):
    p = argparse.ArgumentParser(prog="shake_apply.py", description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--camera", help="camera object name (default: the scene camera)")
    p.add_argument("--preset", choices=sorted(rigmath.SHAKE_PRESETS), help="shake preset")
    p.add_argument("--clear", action="store_true", help="remove shake added by this tool")
    p.add_argument("--seed", type=int, default=1, help="0-89; the same seed repeats the same motion")
    p.add_argument("--amount", type=float, default=1.0, help="multiplies every amplitude")
    p.add_argument("--frames", type=int, nargs=2, metavar=("FIRST", "LAST"), help="restrict to this range")
    p.add_argument("--blend", type=int, nargs=2, default=(0, 0), metavar=("IN", "OUT"),
                   help="fade frames inside --frames")
    p.add_argument("--match-focal", type=float, help="keep the on-screen movement this preset has at this lens")
    p.add_argument("--save", type=Path, help="write the .blend here (required inside Blender)")
    p.add_argument("--plan", action="store_true", help="print settings only; no Blender needed")
    p.add_argument("--fps", type=float, default=24.0, help="for --plan")
    p.add_argument("--focal", type=float, default=50.0, help="for --plan, mm on a 36 mm wide sensor")
    p.add_argument("--width", type=int, default=1920, help="for --plan, 16:9 output width in pixels")
    return p.parse_args(argv)


def script_args() -> list[str]:
    if "--" in sys.argv:
        return sys.argv[sys.argv.index("--") + 1:]
    return [] if "bpy" in sys.modules else sys.argv[1:]


def describe(args) -> dict:
    factor = args.match_focal / args.focal if args.match_focal else 1.0
    plan = rigmath.plan_shake(args.preset, args.fps, args.seed, args.amount, factor)
    f_px = rigmath.focal_px(args.focal, args.width, args.width * 9 // 16)
    axes = {0: "pitch", 1: "yaw", 2: "roll"}
    screen = {}
    for item in plan:
        if item["path"] == "delta_rotation_euler" and item["index"] < 2:
            rms = item["strength"] * rigmath.NOISE_RMS_PER_STRENGTH
            key = axes[item["index"]]
            screen[key] = (screen.get(key, 0.0) ** 2 + (rms * f_px) ** 2) ** 0.5
    return {
        "preset": args.preset, "fps": args.fps, "focal_mm": args.focal,
        "rms_screen_px_from_rotation": {k: round(v, 1) for k, v in screen.items()},
        "modifiers": [{**item, "scale": round(item["scale"], 3), "strength": round(item["strength"], 6)}
                      for item in plan],
    }


def main() -> int:
    args = parse_args(script_args())
    if not args.preset and not args.clear:
        print("shake_apply: give --preset or --clear", file=sys.stderr)
        return 1
    if args.plan:
        if not args.preset:
            print("shake_apply: --plan needs --preset", file=sys.stderr)
            return 1
        print(json.dumps(describe(args), indent=2))
        return 0
    try:
        import bpy
    except ImportError:
        print("shake_apply: applying needs Blender; use --plan outside it", file=sys.stderr)
        return 1
    import riglib

    if not args.save:
        print("shake_apply: give --save, otherwise the change is lost when Blender exits", file=sys.stderr)
        return 1
    scene = bpy.context.scene
    cam = bpy.data.objects.get(args.camera) if args.camera else scene.camera
    if cam is None or cam.type != "CAMERA":
        print(f"shake_apply: no camera named {args.camera!r}", file=sys.stderr)
        return 1
    if args.clear:
        riglib.clear_shake(cam)
    else:
        fps = scene.render.fps / scene.render.fps_base
        try:
            riglib.apply_shake(cam, fps=fps, preset=args.preset, seed=args.seed, amount=args.amount,
                               frames=args.frames, blend=tuple(args.blend), match_focal_mm=args.match_focal)
        except ValueError as problem:
            print(f"shake_apply: {problem}", file=sys.stderr)
            return 1
    bpy.ops.wm.save_as_mainfile(filepath=str(args.save.resolve()), compress=True)
    print(f"shake_apply: {'cleared' if args.clear else args.preset} on {cam.name}")
    return 0


if __name__ == "__main__":
    code = main()
    if code:
        sys.exit(code)
