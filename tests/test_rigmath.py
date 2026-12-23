"""Known-answer tests for the pure maths, validators and command-line tools. No Blender needed."""
import json
import math
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS))
import contact_sheet  # noqa: E402
import rigmath  # noqa: E402


def test_full_frame_50mm_field_of_view():
    hfov, vfov = rigmath.fov_deg(50, 1920, 1080)
    assert hfov == pytest.approx(39.598, abs=0.001)  # Blender 5.3.1 reports the same
    assert vfov == pytest.approx(22.895, abs=0.001)
    assert rigmath.fov_deg(50, 1080, 1920) == pytest.approx((vfov, hfov))


def test_vertical_fit_uses_sensor_height():
    assert rigmath.fov_deg(50, 1920, 1080, fit="VERTICAL")[1] == pytest.approx(26.991, abs=0.001)


def test_focal_length_round_trip():
    for res in ((1920, 1080), (1080, 1920), (1000, 1000)):
        hfov = rigmath.fov_deg(63.5, *res)[0]
        assert rigmath.focal_for_hfov(hfov, *res) == pytest.approx(63.5)


def test_framing_distance_fills_the_tighter_axis():
    d = rigmath.framing_distance(0.2, 0.5, 85, 1920, 1080, fill=0.8)
    f = rigmath.focal_px(85, 1920, 1080)
    assert 0.5 * f / d == pytest.approx(0.8 * 1080)


def test_dolly_zoom_is_proportional():
    assert rigmath.dolly_zoom_focal(35, 2, 5) == pytest.approx(87.5)


def test_orbit_and_crane_geometry():
    assert rigmath.orbit_position((0, 0, 0), 2, 1, 0) == pytest.approx((0, -2, 1))
    assert rigmath.orbit_position((0, 0, 0), 2, 1, 90) == pytest.approx((2, 0, 1))
    e = rigmath.crane_elevation_for_height(3.0, 1.4, 2.5)
    assert rigmath.crane_tip((0, 0, 0), 1.4, 2.5, 30, e)[2] == pytest.approx(3.0)
    with pytest.raises(ValueError):
        rigmath.crane_elevation_for_height(10, 1, 2)


def test_ease_curves_and_peak_speed():
    for ease in rigmath.EASES:
        assert rigmath.ease_value(0, ease) == pytest.approx(0)
        assert rigmath.ease_value(1, ease) == pytest.approx(1)
        slope = max((rigmath.ease_value((i + 1) / 2000, ease) - rigmath.ease_value(i / 2000, ease)) * 2000
                    for i in range(2000))
        assert slope == pytest.approx(rigmath.peak_speed_factor(ease), rel=0.002)


def test_noise_calibration():
    assert rigmath.noise_scale_for_hz(2.0, 24) == pytest.approx(6.444)
    assert rigmath.noise_scale_for_hz(100.0, 24) == rigmath.NOISE_MIN_SCALE
    assert rigmath.noise_strength_for_rms(0.126) == pytest.approx(1.0)


def test_shake_plan_is_deterministic_and_uses_distinct_seeds():
    a = rigmath.plan_shake("handheld-calm", 24, seed=7)
    assert a == rigmath.plan_shake("handheld-calm", 24, seed=7)
    assert len({m["phase"] for m in a}) == len(a)
    assert all(m["phase"] == int(m["phase"]) for m in a)
    seeds = [m["phase"] for s in range(90) for m in rigmath.plan_shake("handheld-calm", 24, seed=s)]
    assert len(seeds) == len(set(seeds))


@pytest.mark.parametrize("preset", sorted(rigmath.SHAKE_PRESETS))
def test_presets_stay_below_the_aliasing_limit(preset):
    for item in rigmath.plan_shake(preset, 24):
        assert item["scale"] >= rigmath.NOISE_MIN_SCALE and item["strength"] > 0


@pytest.mark.parametrize("path", ["templates/rig-spec.json", "examples/basic/orbit.json",
                                  "examples/intermediate/four-rigs.json", "examples/advanced/spot.json"])
def test_shipped_specs_are_valid(path):
    spec = json.loads((ROOT / path).read_text(encoding="utf-8"))
    assert rigmath.validate_spec(spec) == []
    if spec.get("cuts"):
        errors, warnings = rigmath.validate_cuts(spec["cuts"], {r["name"] for r in spec["rigs"]},
                                                 spec["min_shot_frames"])
        assert errors == [] and warnings == []


def test_templates_match_the_code():
    limits = json.loads((ROOT / "templates/rig-limits.json").read_text(encoding="utf-8"))
    assert limits == pytest.approx(rigmath.DEFAULT_LIMITS, rel=1e-5)
    cuts = json.loads((ROOT / "templates/cuts.json").read_text(encoding="utf-8"))
    assert rigmath.validate_cuts(cuts["cuts"]) == ([], [])


@pytest.mark.parametrize("change, message", [
    ({"type": "gimbal"}, "type must be"),
    ({"frames": [10, 10]}, "end after"),
    ({"radius": 0}, "radius"),
    ({"aim": [0, 0]}, "aim"),
    ({"shake": {"preset": "quake"}}, "shake.preset"),
    ({"look": "locked"}, "dolly rigs only"),
    ({"heigth": 1}, "unknown key 'heigth'"),
    ({"radius": "2"}, "radius"),
    ({"radius": True}, "radius"),
    ({"frames": [1.5, 9]}, "whole frame"),
    ({"lens": {"focal": 85}}, "unknown key 'focal'"),
    ({"lens": {"sensor": [0, 24]}}, "sensor must be"),
    ({"shake": "walking"}, "shake.preset"),
    ({"shake": {"preset": "walking", "strength": 2}}, "unknown key 'strength'"),
    ({"look": "path", "dolly_zoom": True}, "dolly_zoom needs"),
])
def test_spec_errors_are_reported(change, message):
    rig = {"name": "a", "type": "orbit", "frames": [1, 10], "pivot": [0, 0, 0], "radius": 1,
           "azimuth_deg": [0, 10], "aim": [0, 0, 0]}
    rig.update(change)
    assert any(message in e for e in rigmath.validate_spec({"rigs": [rig]}))


def test_spec_level_errors_and_custom_sensor():
    rig = {"name": "a", "type": "dolly", "frames": [1, 10], "start": [0, -3, 1], "end": [0, -2, 1],
           "aim": [0, 0, 0], "_note": "ignored", "lens": {"focal_mm": 35, "sensor": [27.99, 19.22]}}
    assert rigmath.validate_spec({"rigs": [rig], "resolution": [1080, 1920]}) == []
    for change, message in (({"resolution": "1080x1920"}, "resolution"), ({"safe_areas": "r95"}, "safe_areas"),
                            ({"fps": 0}, "fps"), ({"rig": []}, "unknown key 'rig'")):
        assert any(message in e for e in rigmath.validate_spec({"rigs": [rig], **change}))
    assert rigmath.validate_spec({"rigs": ["a"]}) == ["rigs[0] must be a JSON object"]
    done = run(SCRIPTS / "lens_calc.py", "fov", "--focal", "35", "--sensor", "36x24")
    assert json.loads(done.stdout)["hfov_deg"] == pytest.approx(54.432, abs=0.001)


def test_cut_list_gaps_overlaps_and_unknown_cameras():
    cuts = [{"camera": "a", "start": 1, "end": 20}, {"camera": "b", "start": 25, "end": 30},
            {"camera": "c", "start": 28, "end": 60}]
    errors, warnings = rigmath.validate_cuts(cuts, {"a", "b"}, 12)
    text = " | ".join(errors)
    assert "21-24 belong to no shot" in text and "overlaps" in text and "'c'" in text
    assert any("only 6 frames" in w for w in warnings)


def test_crop_window_and_evaluation():
    x0, y0, x1, y1 = rigmath.crop_window(16 / 9, 9 / 16)
    assert (x1 - x0) == pytest.approx((9 / 16) / (16 / 9)) and (y0, y1) == (0.0, 1.0)
    samples = [{"frame": 1, "camera": "c", "subject_box": [0.2, 0.2, 0.5, 0.8], "pan_widths_per_s": 0.5},
               {"frame": 2, "camera": "c", "subject_box": None, "roll_deg": 2.0}]
    issues = {i["check"]: i for i in rigmath.evaluate_samples(samples, crops=[9 / 16])}
    assert issues["pan_speed"]["severity"] == "warning"
    assert issues["roll"]["severity"] == "error"
    assert issues["subject_cut_off"]["frames"] == 1
    assert issues["subject_outside_crop_0.562"]["frames"] == 2


def test_contact_sheet_grouping():
    rows = contact_sheet.group(["b_0010.png", "a_0002.png", "b_0001.png", "notes.png"])
    assert rows == {"a": [(2, "a_0002.png")], "b": [(1, "b_0001.png"), (10, "b_0010.png")]}


def run(*args):
    return subprocess.run([sys.executable, *map(str, args)], capture_output=True, text=True)


@pytest.mark.parametrize("script", ["rig_build", "shake_apply", "bind_markers", "rig_check", "lens_calc",
                                    "contact_sheet"])
def test_help(script):
    done = run(SCRIPTS / f"{script}.py", "--help")
    assert done.returncode == 0 and "usage" in done.stdout


def test_cli_exit_codes(tmp_path):
    assert run(SCRIPTS / "rig_build.py", "--spec", ROOT / "templates/rig-spec.json", "--check-only").returncode == 0
    assert run(SCRIPTS / "bind_markers.py", "--cuts", ROOT / "templates/cuts.json", "--check-only").returncode == 0
    saved = tmp_path / "s.json"
    for roll, code in ((0.0, 0), (3.0, 2)):
        saved.write_text(json.dumps({"frame_aspect": 1.7778,
                                     "samples": [{"frame": 1, "camera": "c", "roll_deg": roll}]}), encoding="utf-8")
        assert run(SCRIPTS / "rig_check.py", "--samples", saved).returncode == code
    done = run(SCRIPTS / "lens_calc.py", "dolly-zoom", "--focal", "35", "--from", "2", "--to", "5")
    assert json.loads(done.stdout)["end_focal_mm"] == 87.5
    assert run(SCRIPTS / "lens_calc.py", "crane", "--pivot", "1", "--arm", "1", "--heights", "0", "9").returncode == 1
    plan = run(SCRIPTS / "shake_apply.py", "--preset", "walking", "--plan")
    assert math.isclose(json.loads(plan.stdout)["fps"], 24.0)


def test_contact_sheet_without_pillow_or_files(tmp_path):
    done = run(SCRIPTS / "contact_sheet.py", "--dir", tmp_path, "--out", tmp_path / "x.jpg")
    assert done.returncode == 1 and "contact_sheet:" in done.stderr
