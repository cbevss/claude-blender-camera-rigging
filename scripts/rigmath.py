"""Pure camera-rig maths, planning and validation. No bpy imports, so it runs in CI.

Conventions used by every rig in this repository:
  * Blender units are metres, Z is up.
  * Azimuth 0 degrees puts the camera on the -Y side of its pivot, looking towards +Y.
    Positive azimuth moves it anticlockwise seen from above (towards +X).
  * Elevation is positive upwards.
"""
from __future__ import annotations

import math

# name: (width_mm, height_mm). "super35-4perf" is the film gate; digital "Super 35" bodies differ
# by model, so read the recording-area size from the camera's data sheet when matching footage.
SENSORS = {
    "blender-default": (36.0, 24.0),
    "full-frame": (36.0, 24.0),
    "super35-4perf": (24.89, 18.66),
    "aps-c-canon": (22.2, 14.8),
    "micro-four-thirds": (17.3, 13.0),
}

# Measured on Blender 5.3.1 (non-legacy noise, depth 0, strength 1, whole-number phases); see references/fundamentals.md.
NOISE_CYCLES_PER_SCALE = 0.537   # spectral centroid in cycles per frame, multiplied by Scale
NOISE_RMS_PER_STRENGTH = 0.126   # standard deviation of the output per unit Strength
NOISE_PEAK_PER_STRENGTH = 0.33   # largest excursion seen per unit Strength
NOISE_MIN_SCALE = 1.82           # below this, part of the spectrum passes 0.5 cycles per frame

# layer: (frequency_hz, (pitch, yaw, roll) rms degrees, (right, up, back) rms metres)
# These are starting points chosen by eye and arithmetic, not measurements of real operators.
SHAKE_PRESETS = {
    "tripod-breathe": [(0.8, (0.02, 0.02, 0.008), (0.0, 0.0, 0.0))],
    "handheld-calm": [(0.5, (0.18, 0.22, 0.10), (0.006, 0.004, 0.003)),
                      (2.0, (0.04, 0.04, 0.02), (0.001, 0.001, 0.0005))],
    "handheld-urgent": [(0.9, (0.45, 0.55, 0.30), (0.012, 0.010, 0.006)),
                        (3.5, (0.14, 0.14, 0.08), (0.003, 0.003, 0.002))],
    "walking": [(0.9, (0.10, 0.20, 0.25), (0.018, 0.004, 0.003)),
                (1.9, (0.25, 0.06, 0.05), (0.002, 0.020, 0.004))],
    "vehicle": [(1.2, (0.10, 0.05, 0.12), (0.003, 0.008, 0.002)),
                (6.5, (0.05, 0.03, 0.03), (0.001, 0.002, 0.001))],
    "impact": [(6.5, (1.10, 0.80, 0.60), (0.020, 0.025, 0.010))],
}

DEFAULT_LIMITS = {
    "max_roll_deg": 0.5,
    "max_pan_widths_per_s": 1.0 / 7.0,  # RED's seven-second guideline: 24 fps, 180 degree shutter
    "frame_margin": 0.05,               # aim point and subjects stay this far inside each edge
    "min_clearance_m": 0.05,
    "min_focal_mm": 14.0,
    "max_focal_mm": 200.0,
}

EASES = ("linear", "ease", "ease_in", "ease_out")
RIG_TYPES = ("orbit", "dolly", "crane", "path")
# Judgement calls: reported, but they do not fail a shot unless --strict is given.
WARNING_CHECKS = ("pan_speed", "focal_length")


# ---------------------------------------------------------------- optics

def effective_fit(res_x: float, res_y: float, fit: str, pixel_x: float = 1.0, pixel_y: float = 1.0) -> str:
    """Which image axis the sensor dimension is mapped to, following Blender's AUTO rule."""
    if fit == "AUTO":
        return "HORIZONTAL" if res_x * pixel_x >= res_y * pixel_y else "VERTICAL"
    if fit not in ("HORIZONTAL", "VERTICAL"):
        raise ValueError(f"sensor fit must be AUTO, HORIZONTAL or VERTICAL, not {fit!r}")
    return fit


def fit_size_mm(sensor: tuple[float, float], fit: str) -> float:
    """The sensor dimension Blender uses: width for AUTO and HORIZONTAL, height for VERTICAL."""
    return sensor[1] if fit == "VERTICAL" else sensor[0]


def focal_px(focal_mm: float, res_x: int, res_y: int, sensor=(36.0, 24.0), fit: str = "AUTO") -> float:
    """Focal length expressed in output pixels (square pixels)."""
    axis = effective_fit(res_x, res_y, fit)
    pixels = res_x if axis == "HORIZONTAL" else res_y
    return focal_mm / fit_size_mm(sensor, fit) * pixels


def fov_deg(focal_mm: float, res_x: int, res_y: int, sensor=(36.0, 24.0), fit: str = "AUTO") -> tuple[float, float]:
    """(horizontal, vertical) field of view of the rendered frame."""
    f = focal_px(focal_mm, res_x, res_y, sensor, fit)
    return (math.degrees(2 * math.atan(res_x / 2 / f)), math.degrees(2 * math.atan(res_y / 2 / f)))


def focal_for_hfov(hfov: float, res_x: int, res_y: int, sensor=(36.0, 24.0), fit: str = "AUTO") -> float:
    f_px = res_x / 2 / math.tan(math.radians(hfov) / 2)
    axis = effective_fit(res_x, res_y, fit)
    pixels = res_x if axis == "HORIZONTAL" else res_y
    return f_px / pixels * fit_size_mm(sensor, fit)


def framing_distance(size_w: float, size_h: float, focal_mm: float, res_x: int, res_y: int,
                     sensor=(36.0, 24.0), fit: str = "AUTO", fill: float = 0.8) -> float:
    """Distance along the view axis at which a size_w x size_h plane fills `fill` of the tighter axis."""
    if not 0 < fill <= 1:
        raise ValueError("fill must be in (0, 1]")
    f = focal_px(focal_mm, res_x, res_y, sensor, fit)
    return max(size_w * f / (fill * res_x), size_h * f / (fill * res_y))


def dolly_zoom_focal(focal0_mm: float, distance0: float, distance: float) -> float:
    """Focal length that keeps an object on the focus plane the same size on screen."""
    if distance0 <= 0 or distance <= 0:
        raise ValueError("distances must be positive")
    return focal0_mm * distance / distance0


def max_pan_deg_per_s(hfov: float, seconds_per_width: float = 7.0) -> float:
    return hfov / seconds_per_width


def px_from_degrees(deg: float, f_px: float) -> float:
    return f_px * math.tan(math.radians(deg))


def degrees_from_px(px: float, f_px: float) -> float:
    return math.degrees(math.atan(px / f_px))


# ---------------------------------------------------------------- rig geometry

def orbit_position(pivot, radius: float, height: float, azimuth_deg: float):
    a = math.radians(azimuth_deg)
    return (pivot[0] + radius * math.sin(a), pivot[1] - radius * math.cos(a), pivot[2] + height)


def crane_tip(base, pivot_height: float, arm: float, swing_deg: float, elevation_deg: float):
    """World position of the end of the boom."""
    e = math.radians(elevation_deg)
    return orbit_position((base[0], base[1], base[2] + pivot_height), arm * math.cos(e), arm * math.sin(e), swing_deg)


def crane_elevation_for_height(tip_height: float, pivot_height: float, arm: float) -> float:
    """Boom elevation in degrees that puts the tip at tip_height above the base."""
    s = (tip_height - pivot_height) / arm
    if not -1.0 <= s <= 1.0:
        raise ValueError(f"an arm of {arm} m on a {pivot_height} m pivot cannot reach {tip_height} m")
    return math.degrees(math.asin(s))


def look_elevation_deg(camera, target) -> float:
    """Angle of the view above (+) or below (-) horizontal."""
    dx, dy, dz = (t - c for c, t in zip(camera, target))
    return math.degrees(math.atan2(dz, math.hypot(dx, dy)))


def ease_value(t: float, ease: str) -> float:
    """Progress 0..1 for Blender's SINE interpolation with the given easing, used in previews and tests."""
    t = min(1.0, max(0.0, t))
    if ease == "linear":
        return t
    if ease == "ease":
        return -(math.cos(math.pi * t) - 1) / 2
    if ease == "ease_in":
        return 1 - math.cos(t * math.pi / 2)
    if ease == "ease_out":
        return math.sin(t * math.pi / 2)
    raise ValueError(f"unknown ease {ease!r}")


def peak_speed_factor(ease: str) -> float:
    """Peak speed divided by mean speed for each ease."""
    return {"linear": 1.0, "ease": math.pi / 2, "ease_in": math.pi / 2, "ease_out": math.pi / 2}[ease]


# ---------------------------------------------------------------- noise shake

def noise_scale_for_hz(hz: float, fps: float) -> float:
    """F-Modifier Scale (frames) whose spectral centroid sits at `hz`, clamped to avoid aliasing."""
    if hz <= 0 or fps <= 0:
        raise ValueError("hz and fps must be positive")
    return max(NOISE_MIN_SCALE, NOISE_CYCLES_PER_SCALE * fps / hz)


def noise_hz_for_scale(scale: float, fps: float) -> float:
    return NOISE_CYCLES_PER_SCALE * fps / scale


def noise_strength_for_rms(rms: float) -> float:
    return rms / NOISE_RMS_PER_STRENGTH


def plan_shake(preset: str, fps: float, seed: int = 1, amount: float = 1.0, rotation_factor: float = 1.0):
    """Turn a preset into Noise modifier settings.

    Returns a list of dicts: path, index, layer, scale, strength (radians or metres), phase, hz.
    Phases are whole numbers that differ per channel and layer, so no two curves are correlated.
    """
    if preset not in SHAKE_PRESETS:
        raise ValueError(f"unknown shake preset {preset!r}; choose from {', '.join(sorted(SHAKE_PRESETS))}")
    if amount < 0 or rotation_factor < 0:
        raise ValueError("amount and rotation_factor must not be negative")
    out = []
    for layer, (hz, rot, loc) in enumerate(SHAKE_PRESETS[preset]):
        channels = [("delta_rotation_euler", i, math.radians(rot[i]) * rotation_factor) for i in range(3)]
        channels += [("delta_location", i, loc[i]) for i in range(3)]
        for n, (path, index, rms) in enumerate(channels):
            if rms * amount <= 0:
                continue
            out.append({
                "path": path, "index": index, "layer": layer, "hz": hz,
                "scale": noise_scale_for_hz(hz, fps),
                "strength": noise_strength_for_rms(rms * amount),
                "phase": float((seed % 90) * 12 + layer * 6 + n + 1),
            })
    return out


# ---------------------------------------------------------------- validation

_SPEC_KEYS = {"fps", "resolution", "safe_areas", "min_shot_frames", "rigs", "cuts"}
_RIG_KEYS = {"name", "type", "frames", "ease", "look", "aim", "screen_up", "focus", "focus_to", "rack_frames",
             "fstop", "lens", "dolly_zoom", "shake"}
_TYPE_KEYS = {
    "orbit": {"pivot", "radius", "height", "azimuth_deg", "radius_end", "height_end"},
    "dolly": {"start", "end"},
    "crane": {"base", "pivot_height", "arm_length", "arm_length_end", "swing_deg", "elevation_deg"},
    "path": {"points", "cyclic", "progress"},
}
_LENS_KEYS = {"focal_mm", "sensor", "fit", "clip_start", "clip_end", "shift_x", "shift_y"}
_SHAKE_KEYS = {"preset", "seed", "amount", "frames", "blend", "match_focal_mm"}


def _number(value) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _unknown(mapping, allowed, label, errors):
    """A misspelt key would otherwise be ignored and a default used in its place."""
    for key in mapping:
        if key not in allowed and not str(key).startswith("_"):
            errors.append(f"{label} has unknown key {key!r}; expected one of {', '.join(sorted(allowed))}")


def _numbers(mapping, keys, label, errors, positive=False):
    for key in keys:
        if key in mapping and not (_number(mapping[key]) and (mapping[key] > 0 or not positive)):
            errors.append(f"{label}.{key} must be a {'positive ' if positive else ''}number")


def _point(value, label, errors):
    if not (isinstance(value, (list, tuple)) and len(value) == 3 and all(_number(v) for v in value)):
        errors.append(f"{label} must be [x, y, z]")


def _pair(value, label, errors):
    if not (isinstance(value, (list, tuple)) and len(value) == 2 and all(_number(v) for v in value)):
        errors.append(f"{label} must be [start, end]")
        return False
    return True


def _frame_range(value, label, errors):
    if not _pair(value, label, errors):
        return
    if any(v != int(v) for v in value):
        errors.append(f"{label} must be whole frame numbers")
    elif not value[1] > value[0]:
        errors.append(f"{label} must end after it starts")


def sensor_size(value) -> tuple[float, float]:
    """A preset name from SENSORS, or an explicit [width_mm, height_mm]."""
    if isinstance(value, str) and value in SENSORS:
        return SENSORS[value]
    if isinstance(value, (list, tuple)) and len(value) == 2 and all(_number(v) and v > 0 for v in value):
        return (float(value[0]), float(value[1]))
    raise ValueError(f"sensor must be [width_mm, height_mm] or one of {', '.join(SENSORS)}")


def validate_spec(spec: dict) -> list[str]:
    """Return a list of problems; an empty list means the spec can be built."""
    errors: list[str] = []
    if not isinstance(spec, dict):
        return ["spec must be a JSON object"]
    if not isinstance(spec.get("rigs"), list) or not spec["rigs"]:
        return ["spec needs a non-empty 'rigs' list"]
    _unknown(spec, _SPEC_KEYS, "spec", errors)
    _numbers(spec, ("fps",), "spec", errors, positive=True)
    if "resolution" in spec:
        size = spec["resolution"]
        if not (isinstance(size, list) and len(size) == 2 and all(type(v) is int and v >= 16 for v in size)):
            errors.append("spec.resolution must be [width, height] in whole pixels")
    if "safe_areas" in spec and spec["safe_areas"] != "ebu-r95":
        errors.append("spec.safe_areas must be 'ebu-r95'; leave it out to keep the file's own")
    names = set()
    for i, rig in enumerate(spec["rigs"]):
        where = f"rigs[{i}]"
        if not isinstance(rig, dict):
            errors.append(f"{where} must be a JSON object")
            continue
        name = rig.get("name")
        if not isinstance(name, str) or not name:
            errors.append(f"{where}.name is required")
        elif name in names:
            errors.append(f"{where}.name {name!r} is used twice")
        elif len(name) > 40:
            errors.append(f"{where}.name is longer than 40 characters")
        if isinstance(name, str):
            names.add(name)
        kind = rig.get("type")
        if kind not in RIG_TYPES:
            errors.append(f"{where}.type must be one of {', '.join(RIG_TYPES)}")
            continue
        _unknown(rig, _RIG_KEYS | _TYPE_KEYS[kind], f"{where} ({kind})", errors)
        _frame_range(rig.get("frames"), f"{where}.frames", errors)
        _numbers(rig, ("fstop", "radius_end", "arm_length_end"), where, errors, positive=True)
        _numbers(rig, ("height", "height_end"), where, errors)
        if rig.get("ease", "ease") not in EASES:
            errors.append(f"{where}.ease must be one of {', '.join(EASES)}")
        aim = rig.get("aim")
        look = rig.get("look", "aim")
        if look not in ("aim", "locked", "path"):
            errors.append(f"{where}.look must be aim, locked or path")
        if look == "locked" and kind != "dolly":
            errors.append(f"{where}.look 'locked' applies to dolly rigs only")
        if look == "path" and kind != "path":
            errors.append(f"{where}.look 'path' applies to path rigs only")
        if rig.get("dolly_zoom") and look != "aim":
            errors.append(f"{where}: dolly_zoom needs look 'aim'")
        if not isinstance(aim, str):
            _point(aim, f"{where}.aim", errors)
        if "screen_up" in rig:
            _point(rig["screen_up"], f"{where}.screen_up", errors)
            if isinstance(aim, str):
                errors.append(f"{where}.screen_up needs an aim point, not an object name")
        for key in ("focus", "focus_to"):
            if key in rig and not isinstance(rig[key], str):
                _point(rig[key], f"{where}.{key}", errors)
        if "focus_to" in rig:
            _frame_range(rig.get("rack_frames"), f"{where}.rack_frames", errors)
            first = rig.get("focus", aim)
            if isinstance(first, str) != isinstance(rig["focus_to"], str):
                errors.append(f"{where}: focus and focus_to must both be points or both be object names")
        if kind == "orbit":
            _point(rig.get("pivot"), f"{where}.pivot", errors)
            _numbers({"radius": rig.get("radius")}, ("radius",), where, errors, positive=True)
            _pair(rig.get("azimuth_deg"), f"{where}.azimuth_deg", errors)
        elif kind == "dolly":
            _point(rig.get("start"), f"{where}.start", errors)
            _point(rig.get("end"), f"{where}.end", errors)
            if rig.get("start") == rig.get("end"):
                errors.append(f"{where}: start and end are the same point")
        elif kind == "crane":
            _point(rig.get("base"), f"{where}.base", errors)
            required = ("arm_length", "pivot_height")
            _numbers({k: rig.get(k) for k in required}, required, where, errors, positive=True)
            _pair(rig.get("swing_deg"), f"{where}.swing_deg", errors)
            if _pair(rig.get("elevation_deg"), f"{where}.elevation_deg", errors):
                if max(abs(v) for v in rig["elevation_deg"]) > 85:
                    errors.append(f"{where}.elevation_deg beyond 85 makes the boom swing meaningless")
        elif kind == "path":
            points = rig.get("points")
            if not isinstance(points, list) or len(points) < 2:
                errors.append(f"{where}.points needs at least two [x, y, z] points")
            else:
                for j, p in enumerate(points):
                    _point(p, f"{where}.points[{j}]", errors)
            progress = rig.get("progress", [0.0, 1.0])
            if _pair(progress, f"{where}.progress", errors) and not rig.get("cyclic"):
                if min(progress) < 0 or max(progress) > 1:
                    errors.append(f"{where}.progress outside 0..1 runs off the end of an open path")
        shake = rig.get("shake")
        if shake is not None:
            if not isinstance(shake, dict) or shake.get("preset") not in SHAKE_PRESETS:
                errors.append(f"{where}.shake.preset must be one of {', '.join(sorted(SHAKE_PRESETS))}")
            else:
                _unknown(shake, _SHAKE_KEYS, f"{where}.shake", errors)
                _numbers(shake, ("match_focal_mm",), f"{where}.shake", errors, positive=True)
                if type(shake.get("seed", 1)) is not int:
                    errors.append(f"{where}.shake.seed must be a whole number")
                if not (_number(shake.get("amount", 1)) and shake.get("amount", 1) >= 0):
                    errors.append(f"{where}.shake.amount must be zero or more")
                if "frames" in shake:
                    _frame_range(shake["frames"], f"{where}.shake.frames", errors)
                if "blend" in shake:
                    _pair(shake["blend"], f"{where}.shake.blend", errors)
        lens = rig.get("lens", {})
        if not isinstance(lens, dict):
            errors.append(f"{where}.lens must be a JSON object such as {{\"focal_mm\": 50}}")
            continue
        _unknown(lens, _LENS_KEYS, f"{where}.lens", errors)
        _numbers(lens, ("clip_start", "clip_end"), f"{where}.lens", errors, positive=True)
        _numbers(lens, ("shift_x", "shift_y"), f"{where}.lens", errors)
        if not (_number(lens.get("focal_mm", 50)) and lens.get("focal_mm", 50) >= 1):
            errors.append(f"{where}.lens.focal_mm must be at least 1")
        try:
            sensor_size(lens.get("sensor", "full-frame"))
        except ValueError as problem:
            errors.append(f"{where}.lens.{problem}")
        if lens.get("fit", "AUTO") not in ("AUTO", "HORIZONTAL", "VERTICAL"):
            errors.append(f"{where}.lens.fit must be AUTO, HORIZONTAL or VERTICAL")
    return errors


def validate_cuts(cuts: list[dict], cameras: set[str] | None = None, min_frames: int = 12) -> tuple[list[str], list[str]]:
    """(errors, warnings) for a cut list of {camera, start, end, name?}; frames are inclusive."""
    errors, warnings = [], []
    if not cuts:
        return ["the cut list is empty"], warnings
    for i, cut in enumerate(cuts):
        for key in ("camera", "start", "end"):
            if key not in cut:
                errors.append(f"cuts[{i}] has no {key!r}")
        if any(k in cut and not isinstance(cut[k], int) for k in ("start", "end")):
            errors.append(f"cuts[{i}]: start and end must be whole frame numbers")
    if errors:
        return errors, warnings
    previous = None
    for i, cut in enumerate(sorted(cuts, key=lambda c: c["start"])):
        label = cut.get("name") or f"cut at frame {cut['start']}"
        if cut["end"] < cut["start"]:
            errors.append(f"{label}: ends before it starts")
        if cameras is not None and cut["camera"] not in cameras:
            errors.append(f"{label}: no camera named {cut['camera']!r}")
        length = cut["end"] - cut["start"] + 1
        if 0 < length < min_frames:
            warnings.append(f"{label}: only {length} frames (minimum asked for is {min_frames})")
        if previous is not None:
            if cut["start"] <= previous["end"]:
                errors.append(f"{label}: overlaps the previous shot, which ends at {previous['end']}")
            elif cut["start"] > previous["end"] + 1:
                errors.append(f"{label}: frames {previous['end'] + 1}-{cut['start'] - 1} belong to no shot")
            if cut["camera"] == previous["camera"]:
                warnings.append(f"{label}: same camera as the previous shot, so there is no visible cut")
        previous = cut
    return errors, warnings


# ---------------------------------------------------------------- quality control

def crop_window(frame_aspect: float, crop_aspect: float):
    """Centred crop of crop_aspect (w/h) inside a frame of frame_aspect, as (x0, y0, x1, y1) in 0..1."""
    if crop_aspect <= frame_aspect:
        w = crop_aspect / frame_aspect
        return ((1 - w) / 2, 0.0, (1 + w) / 2, 1.0)
    h = frame_aspect / crop_aspect
    return (0.0, (1 - h) / 2, 1.0, (1 + h) / 2)


def outside(bounds, window, margin: float) -> bool:
    """True if the NDC box (x0, y0, x1, y1) leaves `window` shrunk by `margin` of its own size."""
    mx = (window[2] - window[0]) * margin
    my = (window[3] - window[1]) * margin
    return (bounds[0] < window[0] + mx or bounds[1] < window[1] + my
            or bounds[2] > window[2] - mx or bounds[3] > window[3] - my)


def evaluate_samples(samples: list[dict], limits: dict | None = None, frame_aspect: float = 16 / 9,
                     crops: list[float] | None = None) -> list[dict]:
    """Judge per-frame measurements. Returns one entry per (camera, check) with the frames that fail.

    A sample holds: frame, camera, and any of roll_deg, pan_widths_per_s, aim_ndc [x, y, depth],
    subject_box [x0, y0, x1, y1] (None when a corner is behind the camera), clearance_m,
    occluded_by, focal_mm.
    """
    lim = dict(DEFAULT_LIMITS)
    lim.update(limits or {})
    failures: dict[tuple[str, str], list] = {}

    def fail(sample, check, value):
        failures.setdefault((sample["camera"], check), []).append((sample["frame"], value))

    full = (0.0, 0.0, 1.0, 1.0)
    for s in samples:
        if abs(s.get("roll_deg", 0.0)) > lim["max_roll_deg"]:
            fail(s, "roll", round(s["roll_deg"], 2))
        if s.get("pan_widths_per_s", 0.0) > lim["max_pan_widths_per_s"] + 1e-9:
            fail(s, "pan_speed", round(s["pan_widths_per_s"], 3))
        aim = s.get("aim_ndc")
        if aim is not None:
            if aim[2] <= 0 or outside((aim[0], aim[1], aim[0], aim[1]), full, lim["frame_margin"]):
                fail(s, "aim_off_frame", [round(v, 3) for v in aim])
        if "subject_box" in s:
            box = s["subject_box"]
            if box is None or outside(box, full, lim["frame_margin"]):
                fail(s, "subject_cut_off", box and [round(v, 3) for v in box])
            for aspect in crops or []:
                if box is None or outside(box, crop_window(frame_aspect, aspect), lim["frame_margin"]):
                    fail(s, f"subject_outside_crop_{aspect:.3f}", box and [round(v, 3) for v in box])
        if s.get("clearance_m") is not None and s["clearance_m"] < lim["min_clearance_m"]:
            fail(s, "clearance", round(s["clearance_m"], 3))
        if s.get("occluded_by"):
            fail(s, "occluded", s["occluded_by"])
        focal = s.get("focal_mm")
        if focal is not None and not lim["min_focal_mm"] <= focal <= lim["max_focal_mm"]:
            fail(s, "focal_length", round(focal, 1))
    return [
        {"camera": cam, "check": check,
         "severity": "warning" if check in WARNING_CHECKS else "error", "frames": len(hits), "first": hits[0][0], "last": hits[-1][0],
         "example": hits[0][1]}
        for (cam, check), hits in sorted(failures.items())
    ]
