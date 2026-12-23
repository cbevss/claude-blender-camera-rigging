"""Build camera rigs from a JSON spec inside Blender, then optionally save or render them.

    blender -b -t 4 --python-exit-code 1 --python rig_build.py -- --spec spec.json --save shot.blend
    blender -b -t 4 shot.blend --python-exit-code 1 --python rig_build.py -- --spec spec.json --render out --frames 1,24,48

Without a .blend file or --scene, the rigs are built in an empty scene. --scene runs a Python file
that defines build(), for example a procedural set. Exit code: 0 on success, 1 on an error.
"""
from __future__ import annotations

import argparse
import json
import runpy
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import rigmath  # noqa: E402


def parse_args(argv: list[str]):
    p = argparse.ArgumentParser(prog="rig_build.py", description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--spec", required=True, type=Path, help="rig spec JSON (see templates/rig-spec.json)")
    p.add_argument("--scene", type=Path, help="Python file whose build() creates the set")
    p.add_argument("--save", type=Path, help="write the result to this .blend file")
    p.add_argument("--render", type=Path, help="render stills into this folder")
    p.add_argument("--frames", help="comma separated frames to render (default: first, middle, last of each rig)")
    p.add_argument("--animation", action="store_true",
                   help="render every frame of the scene range instead of stills (honours camera markers)")
    p.add_argument("--resolution", help="WIDTHxHEIGHT for renders (default: the scene's shape, longer side 960)")
    p.add_argument("--engine", choices=["CYCLES", "EEVEE"], default="CYCLES")
    p.add_argument("--samples", type=int, default=32, help="Cycles samples (default 32, denoised)")
    p.add_argument("--report", type=Path, help="write what was built as JSON")
    p.add_argument("--check-only", action="store_true", help="validate the spec and stop (runs without Blender)")
    return p.parse_args(argv)


def script_args() -> list[str]:
    """Inside Blender only the words after -- belong to this script."""
    if "--" in sys.argv:
        return sys.argv[sys.argv.index("--") + 1:]
    return [] if "bpy" in sys.modules else sys.argv[1:]


def setup_render(scene, args) -> None:
    if args.resolution:
        width, height = (int(v) for v in args.resolution.lower().split("x"))
    else:
        width, height = scene.render.resolution_x, scene.render.resolution_y
        factor = 960 / max(width, height)
        width, height = (2 * max(1, round(v * factor / 2)) for v in (width, height))
    scene.render.resolution_x, scene.render.resolution_y = width, height
    scene.render.resolution_percentage = 100
    if args.engine == "CYCLES":
        scene.render.engine = "CYCLES"
    else:
        try:
            scene.render.engine = "BLENDER_EEVEE"
        except TypeError:  # the identifier used by 4.2 to 4.5
            scene.render.engine = "BLENDER_EEVEE_NEXT"
    if args.engine == "CYCLES":
        scene.cycles.samples = args.samples
        scene.cycles.use_denoising = True
        scene.cycles.device = "CPU"
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"


def render(built: dict, spec: dict, args) -> list[dict]:
    import bpy
    scene = bpy.context.scene
    setup_render(scene, args)
    out = args.render.resolve()
    out.mkdir(parents=True, exist_ok=True)
    done = []
    if args.animation:
        scene.render.filepath = str(out / "frame_")
        bpy.ops.render.render(animation=True)
        return [{"frames": [scene.frame_start, scene.frame_end], "pattern": "frame_####.png"}]
    # A camera marker overrides scene.camera when a frame is rendered, so drop them for per-rig stills.
    for marker in [m for m in scene.timeline_markers if m.camera is not None]:
        scene.timeline_markers.remove(marker)
    for rig in spec["rigs"]:
        first, last = (int(v) for v in rig["frames"])
        frames = [int(v) for v in args.frames.split(",")] if args.frames else [first, (first + last) // 2, last]
        for frame in frames:
            scene.frame_set(frame)
            scene.camera = built[rig["name"]]["camera"]
            path = out / f"{rig['name']}_{frame:04d}.png"
            scene.render.filepath = str(path)
            bpy.ops.render.render(write_still=True)
            done.append({"rig": rig["name"], "frame": frame, "file": path.name,
                         "focal_mm": round(scene.camera.data.lens, 2)})
    return done


def main() -> int:
    args = parse_args(script_args())
    try:
        spec = json.loads(args.spec.read_text(encoding="utf-8"))
    except (OSError, ValueError) as problem:
        print(f"rig_build: cannot read {args.spec}: {problem}", file=sys.stderr)
        return 1
    problems = rigmath.validate_spec(spec)
    if not problems and spec.get("cuts"):
        problems, _ = rigmath.validate_cuts(spec["cuts"], {r["name"] for r in spec["rigs"]},
                                            spec.get("min_shot_frames", 12))
    if problems:
        for line in problems:
            print(f"rig_build: {line}", file=sys.stderr)
        return 1
    if args.check_only:
        print(f"spec is valid: {len(spec['rigs'])} rig(s)")
        return 0
    try:
        import bpy
    except ImportError:
        print("rig_build: run this inside Blender (blender -b --python rig_build.py -- ...)", file=sys.stderr)
        return 1
    import riglib

    if not bpy.data.filepath:  # no .blend was opened, so clear the startup cube, camera and light
        for obj in list(bpy.data.objects):
            bpy.data.objects.remove(obj)
    if args.scene:
        runpy.run_path(str(args.scene.resolve()))["build"]()
    built = riglib.build_spec(spec)
    scene = bpy.context.scene
    report = {
        "blender": bpy.app.version_string,
        "rigs": [{"name": n, "camera": r["camera"].name, "frames": r["frames"],
                  "focal_mm": round(r["camera"].data.lens, 2)} for n, r in built.items()],
        "markers": [{"name": m.name, "frame": m.frame, "camera": m.camera.name}
                    for m in sorted(scene.timeline_markers, key=lambda m: m.frame) if m.camera],
    }
    if args.save:
        args.save.resolve().parent.mkdir(parents=True, exist_ok=True)
        bpy.ops.wm.save_as_mainfile(filepath=str(args.save.resolve()), compress=True)
    if args.render:
        report["renders"] = render(built, spec, args)
    if args.report:
        args.report.resolve().parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print("rig_build:", json.dumps(report["rigs"]))
    return 0


if __name__ == "__main__":
    code = main()
    if code:
        sys.exit(code)
