"""Integration checks in a real Blender. Skipped when Blender is not available.

Set RIG_BLENDER to a Blender executable (or a .py launcher) if `blender` is not on PATH.
"""
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
BLENDER = os.environ.get("RIG_BLENDER") or shutil.which("blender")

pytestmark = pytest.mark.skipif(BLENDER is None, reason="Blender not found (set RIG_BLENDER)")


def command():
    if BLENDER.endswith(".py"):
        return [sys.executable, BLENDER]
    return [BLENDER, "-b", "--factory-startup"]


@pytest.fixture(scope="module")
def results(tmp_path_factory):
    out = tmp_path_factory.mktemp("blender") / "results.json"
    done = subprocess.run([*command(), "--python-exit-code", "1", "--python", str(HERE / "blender_checks.py"),
                           "--", "--out", str(out)], capture_output=True, text=True, errors="replace", timeout=2400)
    assert done.returncode == 0, done.stdout[-3000:] + done.stderr[-3000:]
    return json.loads(out.read_text(encoding="utf-8"))


def test_rebuild_does_not_duplicate(results):
    assert results["objects_after_rebuild_unchanged"]


def test_cameras_are_where_the_maths_says(results):
    for rig, error in results["position_error_m"].items():
        assert error < 2e-3, rig


def test_aim_and_level(results):
    assert results["aim_error_deg"] < 0.01
    assert results["roll_deg"] < 0.01
    assert results["locked_heading_change_deg"] < 0.01
    assert results["overhead_up_change_deg"] < 1.0
    above, below = results["screen_up_z"]
    assert above > 0.8 and below < -0.8


def test_markers(results):
    assert results["marker_mismatches"] == 0


def test_shake(results):
    assert results["shake_applied"] and results["shake_cleared"]
    assert results["shake_rms_ratio"] == pytest.approx(1.0, abs=0.1)
    assert results["shake_mean_ratio"] < 0.1


def test_bake_matches_the_rig(results):
    assert results["bake_matrix_error"] < 1e-4 and results["bake_constraints"] == 0


def test_named_objects_and_focus_rack(results):
    assert results["rack_x"] == pytest.approx([-0.5, 0.0, 0.5], abs=1e-3)


def test_dolly_zoom_and_sensor_fit(results):
    assert results["dolly_zoom_spread"] < 1e-3
    assert results["portrait_hfov_error_deg"] < 0.01


def test_rebuild_keeps_marker_cameras_and_sets_resolution(results):
    assert results["markers_after_rebuild"] == ["RIG_p1_cam", "RIG_p2_cam"]
    assert results["resolution"] == [1080, 1920]


def test_shot_check_in_a_scene(results):
    for clean in ("check_parent_subject", "check_without_subject", "check_along_path", "check_guide_only"):
        assert results[clean] == [], clean
    assert "occluded" in results["check_post_behind_guide"]
    assert "subject_cut_off" in results["check_moved_subject"]
    assert "no renderable geometry" in results["check_empty_subject"]
