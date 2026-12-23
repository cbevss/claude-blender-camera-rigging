#!/usr/bin/env python3
"""Sensor, lens and rig arithmetic that follows Blender's sensor-fit rules. No Blender needed.

    python lens_calc.py fov --focal 35 --res 1080x1920
    python lens_calc.py lens --hfov 40 --res 1920x1080
    python lens_calc.py frame --size 0.3x0.45 --focal 85 --res 1920x1080 --fill 0.7
    python lens_calc.py dolly-zoom --focal 35 --from 2 --to 5
    python lens_calc.py crane --pivot 1.4 --arm 2.5 --heights 0.6 3.0
    python lens_calc.py pan --focal 50 --res 1920x1080 --degrees 30
    python lens_calc.py noise --hz 2 --fps 24 --rms-degrees 0.1 --focal 50 --res 1920x1080
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import rigmath  # noqa: E402


def size(text: str) -> tuple[float, float]:
    w, sep, h = text.lower().partition("x")
    if not sep:
        raise argparse.ArgumentTypeError(f"expected WIDTHxHEIGHT, got {text!r}")
    return float(w), float(h)


def sensor(text: str) -> tuple[float, float]:
    try:
        return rigmath.sensor_size(text if text in rigmath.SENSORS else size(text))
    except ValueError as problem:
        raise argparse.ArgumentTypeError(str(problem)) from None


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="command", required=True)
    lens = argparse.ArgumentParser(add_help=False)
    lens.add_argument("--res", type=size, default=(1920, 1080), help="output resolution, default 1920x1080")
    lens.add_argument("--sensor", type=sensor, default="full-frame",
                      help=f"WIDTHxHEIGHT in mm, or one of {', '.join(sorted(rigmath.SENSORS))}")
    lens.add_argument("--fit", choices=["AUTO", "HORIZONTAL", "VERTICAL"], default="AUTO")

    a = sub.add_parser("fov", parents=[lens], help="field of view of a focal length")
    a.add_argument("--focal", type=float, required=True)
    a = sub.add_parser("lens", parents=[lens], help="focal length for a horizontal field of view")
    a.add_argument("--hfov", type=float, required=True)
    a = sub.add_parser("frame", parents=[lens], help="camera distance that frames an object")
    a.add_argument("--size", type=size, required=True, help="subject WIDTHxHEIGHT in metres")
    a.add_argument("--focal", type=float, required=True)
    a.add_argument("--fill", type=float, default=0.8, help="fraction of the tighter axis (default 0.8)")
    a = sub.add_parser("dolly-zoom", help="focal length that holds subject size over a move")
    a.add_argument("--focal", type=float, required=True, help="focal length at the start")
    a.add_argument("--from", dest="start", type=float, required=True, help="start distance, m")
    a.add_argument("--to", type=float, required=True, help="end distance, m")
    a = sub.add_parser("crane", help="boom angles that reach two camera heights")
    a.add_argument("--pivot", type=float, required=True, help="pivot height, m")
    a.add_argument("--arm", type=float, required=True, help="boom length, m")
    a.add_argument("--heights", type=float, nargs=2, required=True, metavar=("START", "END"))
    a = sub.add_parser("pan", parents=[lens], help="shortest comfortable duration of a pan")
    a.add_argument("--focal", type=float, required=True)
    a.add_argument("--degrees", type=float, required=True)
    a.add_argument("--ease", choices=rigmath.EASES, default="ease")
    a.add_argument("--seconds-per-width", type=float, default=7.0)
    a = sub.add_parser("noise", parents=[lens], help="Noise modifier Scale and Strength")
    a.add_argument("--hz", type=float, required=True)
    a.add_argument("--fps", type=float, default=24.0)
    a.add_argument("--rms-degrees", type=float, required=True)
    a.add_argument("--focal", type=float, default=50.0)
    return p


def run(args) -> dict:
    if args.command in ("fov", "lens", "frame", "pan", "noise"):
        rx, ry = (int(v) for v in args.res)
        sensor = args.sensor
    if args.command == "fov":
        h, v = rigmath.fov_deg(args.focal, rx, ry, sensor, args.fit)
        return {"hfov_deg": round(h, 3), "vfov_deg": round(v, 3),
                "sensor_applied_to": rigmath.effective_fit(rx, ry, args.fit).lower(),
                "focal_px": round(rigmath.focal_px(args.focal, rx, ry, sensor, args.fit), 1)}
    if args.command == "lens":
        return {"focal_mm": round(rigmath.focal_for_hfov(args.hfov, rx, ry, sensor, args.fit), 3)}
    if args.command == "frame":
        d = rigmath.framing_distance(*args.size, args.focal, rx, ry, sensor, args.fit, args.fill)
        return {"distance_m": round(d, 4)}
    if args.command == "dolly-zoom":
        end = rigmath.dolly_zoom_focal(args.focal, args.start, args.to)
        return {"start_focal_mm": args.focal, "end_focal_mm": round(end, 3)}
    if args.command == "crane":
        angles = [rigmath.crane_elevation_for_height(h, args.pivot, args.arm) for h in args.heights]
        return {"elevation_deg": [round(a, 3) for a in angles],
                "horizontal_reach_m": [round(args.arm * math.cos(math.radians(a)), 3) for a in angles]}
    if args.command == "pan":
        hfov = rigmath.fov_deg(args.focal, rx, ry, sensor, args.fit)[0]
        limit = rigmath.max_pan_deg_per_s(hfov, args.seconds_per_width)
        return {"hfov_deg": round(hfov, 3), "max_deg_per_s": round(limit, 3),
                "min_seconds": round(abs(args.degrees) * rigmath.peak_speed_factor(args.ease) / limit, 2)}
    f_px = rigmath.focal_px(args.focal, rx, ry, sensor, args.fit)
    rms = math.radians(args.rms_degrees)
    scale = rigmath.noise_scale_for_hz(args.hz, args.fps)
    return {"scale": round(scale, 3),
            "hz": round(rigmath.noise_hz_for_scale(scale, args.fps), 3),  # lower than asked when Scale is clamped
            "strength_radians": round(rigmath.noise_strength_for_rms(rms), 6),
            "rms_px": round(f_px * math.tan(rms), 2),
            "expected_peak_px": round(f_px * math.tan(rms * rigmath.NOISE_PEAK_PER_STRENGTH
                                                      / rigmath.NOISE_RMS_PER_STRENGTH), 2)}


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    try:
        print(json.dumps(run(args), indent=2))
    except (ValueError, ZeroDivisionError) as problem:
        print(f"lens_calc: {problem}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
