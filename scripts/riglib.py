"""bpy side of the camera rigs: constraint-based builders, shake and marker binding.

Import from a script that runs inside Blender (tested on 5.3.1):

    import sys; sys.path.insert(0, "<skill>/scripts")
    import riglib
    built = riglib.build_spec(spec)

Every rig has the same outer shape, so tools can rely on it:

    RIG_<name>_...        movers: empties that carry all animation of position
    RIG_<name>_head       carries the aiming constraint and nothing else
    RIG_<name>_cam        the camera, at zero local transform; only shake goes here
    RIG_<name>_aim        what the head looks at
    RIG_<name>_focus      what depth of field focuses on
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
import rigmath  # noqa: E402

_EASE = {"ease": "EASE_IN_OUT", "ease_in": "EASE_IN", "ease_out": "EASE_OUT"}


# ---------------------------------------------------------------- small helpers

def collection(name: str) -> bpy.types.Collection:
    col = bpy.data.collections.get(name)
    if col is None:
        col = bpy.data.collections.new(name)
        bpy.context.scene.collection.children.link(col)
    return col


def remove_rig(name: str) -> None:
    """Delete a previously built rig so that building again does not create .001 copies."""
    col = bpy.data.collections.get(f"RIG_{name}")
    if col is None:
        return
    for obj in list(col.objects):
        data = obj.data
        action = obj.animation_data.action if obj.animation_data else None
        bpy.data.objects.remove(obj)
        if data is not None and data.users == 0:
            bpy.data.batch_remove([data])
        if action is not None and action.users == 0:
            bpy.data.actions.remove(action)
    bpy.data.collections.remove(col)


def new_object(col, name, data=None, parent=None, location=(0, 0, 0), display=None, size=0.15):
    obj = bpy.data.objects.new(name, data)
    col.objects.link(obj)
    obj.parent = parent
    obj.location = location
    if data is None:
        obj.empty_display_type = display or "PLAIN_AXES"
        obj.empty_display_size = size
    return obj


def channelbag(obj):
    """The F-Curves of obj's action slot. Walks layers and strips, the structure used since Blender 4.4."""
    ad = obj.animation_data
    if ad is None or ad.action is None or ad.action_slot is None:
        return None
    for layer in ad.action.layers:
        for strip in layer.strips:
            bag = strip.channelbag(ad.action_slot)
            if bag is not None:
                return bag
    return None


def fcurve(obj, data_path: str, index: int = 0):
    """The F-Curve animating obj.data_path, or None."""
    bag = channelbag(obj)
    return None if bag is None else bag.fcurves.find(data_path, index=index)


def animate(obj, data_path: str, frames, values, ease: str, index: int = -1) -> None:
    """Key `values` at `frames` on obj and give every new segment the requested interpolation."""
    for frame, value in zip(frames, values):
        if index >= 0:
            getattr(obj, data_path)[index] = value
        else:
            # Works for plain properties and for constraint paths such as constraints["X"].influence.
            owner, attr = (obj.path_resolve(data_path.rsplit(".", 1)[0]), data_path.rsplit(".", 1)[1]) \
                if "." in data_path else (obj, data_path)
            setattr(owner, attr, value)
        obj.keyframe_insert(data_path, index=index, frame=frame)
    for curve in channelbag(obj).fcurves:
        if curve.data_path != data_path or (index >= 0 and curve.array_index != index):
            continue
        for key in curve.keyframe_points:
            if ease == "linear":
                key.interpolation = "LINEAR"
            else:
                key.interpolation = "SINE"
                key.easing = _EASE[ease]
        curve.update()


def follow_object(obj, target, name: str, influence: float = 1.0):
    con = obj.constraints.new("COPY_LOCATION")
    con.name = name
    con.target = target
    con.influence = influence
    return con


def point_or_object(value):
    if isinstance(value, str):
        target = bpy.data.objects.get(value)
        if target is None:
            raise ValueError(f"no object named {value!r} to aim or focus on")
        return None, target
    return Vector(value), None


def make_target(col, name, value, display, size):
    point, target = point_or_object(value)
    empty = new_object(col, name, location=point or (0, 0, 0), display=display, size=size)
    if target is not None:
        follow_object(empty, target, "Follow")
    return empty


def track(head, aim, up_from_target: bool = False):
    """Track To keeps the horizon level (local Y up) while -Z, the camera's view axis, points at aim."""
    con = head.constraints.new("TRACK_TO")
    con.name = "Aim"
    con.target = aim
    con.track_axis = "TRACK_NEGATIVE_Z"
    con.up_axis = "UP_Y"
    con.use_target_z = up_from_target
    return con


def settle() -> None:
    bpy.context.view_layer.update()


# ---------------------------------------------------------------- camera, lens, focus, guides

def make_camera(col, name, head, lens: dict):
    data = bpy.data.cameras.new(name)
    sensor = rigmath.sensor_size(lens.get("sensor", "full-frame"))
    data.sensor_width, data.sensor_height = sensor
    data.sensor_fit = lens.get("fit", "AUTO")
    data.lens = lens.get("focal_mm", 50.0)
    data.clip_start = lens.get("clip_start", 0.05)
    data.clip_end = lens.get("clip_end", 1000.0)
    data.shift_x = lens.get("shift_x", 0.0)
    data.shift_y = lens.get("shift_y", 0.0)
    return new_object(col, name, data=data, parent=head)


def set_focus(cam, focus, fstop) -> None:
    cam.data.dof.focus_object = focus
    cam.data.dof.use_dof = fstop is not None
    if fstop is not None:
        cam.data.dof.aperture_fstop = fstop


def set_guides(cam, thirds=True, safe=True, passepartout=0.9) -> None:
    """Viewport-only framing aids. They never appear in renders."""
    cam.data.show_composition_thirds = thirds
    cam.data.show_safe_areas = safe
    cam.data.show_passepartout = True
    cam.data.passepartout_alpha = passepartout


def set_ebu_r95_safe_areas(scene=None) -> None:
    """EBU R 95: action 3.5 % and graphics 5 % in from every edge.

    Blender measures each margin against half the frame, so the property is twice the percentage.
    """
    scene = scene or bpy.context.scene
    scene.safe_areas.title = (0.10, 0.10)
    scene.safe_areas.action = (0.07, 0.07)


# ---------------------------------------------------------------- the four rigs

def _common(rig: dict):
    name = rig["name"]
    remove_rig(name)
    col = collection(f"RIG_{name}")
    aim = make_target(col, f"RIG_{name}_aim", rig["aim"], "SPHERE", 0.06)
    return name, col, aim, rig["frames"], rig.get("ease", "ease")


def _orbit(rig, name, col, aim, frames, ease):
    root = new_object(col, f"RIG_{name}_root", location=rig["pivot"], display="CIRCLE", size=rig["radius"])
    yaw = new_object(col, f"RIG_{name}_yaw", parent=root, display="ARROWS")
    head = new_object(col, f"RIG_{name}_head", parent=yaw,
                      location=(0.0, -rig["radius"], rig.get("height", 0.0)), display="CUBE", size=0.08)
    az = [math.radians(a) for a in rig["azimuth_deg"]]
    animate(yaw, "rotation_euler", frames, az, ease, index=2)
    if "radius_end" in rig:
        animate(head, "location", frames, [-rig["radius"], -rig["radius_end"]], ease, index=1)
    if "height_end" in rig:
        animate(head, "location", frames, [rig.get("height", 0.0), rig["height_end"]], ease, index=2)
    return head


def _dolly(rig, name, col, aim, frames, ease):
    start, end = Vector(rig["start"]), Vector(rig["end"])
    run = end - start
    rail = new_object(col, f"RIG_{name}_rail", location=start, display="ARROWS", size=0.3)
    rail.rotation_mode = "QUATERNION"
    rail.rotation_quaternion = run.to_track_quat("Y", "Z")
    cart = new_object(col, f"RIG_{name}_cart", parent=rail, display="CUBE", size=0.12)
    animate(cart, "location", frames, [0.0, run.length], ease, index=1)
    head = new_object(col, f"RIG_{name}_head", parent=cart, display="CUBE", size=0.08)

    track_mesh = bpy.data.curves.new(f"RIG_{name}_track", "CURVE")
    track_mesh.dimensions = "3D"
    spline = track_mesh.splines.new("POLY")
    spline.points.add(1)
    spline.points[0].co = (0, 0, 0, 1)
    spline.points[1].co = (0, run.length, 0, 1)
    new_object(col, f"RIG_{name}_track", data=track_mesh, parent=rail).hide_render = True

    if rig.get("look", "aim") == "locked":
        # A true dolly or truck: one heading, taken from the start position, held for the whole move.
        settle()
        direction = aim.matrix_world.translation - start
        world = direction.to_track_quat("-Z", "Y")
        head.rotation_mode = "QUATERNION"
        head.rotation_quaternion = rail.rotation_quaternion.inverted() @ world
    return head


def _crane(rig, name, col, aim, frames, ease):
    arm = rig["arm_length"]
    base = new_object(col, f"RIG_{name}_base", location=rig["base"], display="CIRCLE", size=0.4)
    swing = new_object(col, f"RIG_{name}_swing", parent=base, location=(0, 0, rig["pivot_height"]), display="ARROWS")
    boom = new_object(col, f"RIG_{name}_boom", parent=swing, display="SINGLE_ARROW", size=0.3)
    tip = new_object(col, f"RIG_{name}_tip", parent=boom, location=(0, -arm, 0), display="CUBE", size=0.12)
    head = new_object(col, f"RIG_{name}_head", parent=tip, display="CUBE", size=0.08)
    animate(swing, "rotation_euler", frames, [math.radians(a) for a in rig["swing_deg"]], ease, index=2)
    # The boom points along -Y, so a negative rotation about X raises it.
    animate(boom, "rotation_euler", frames, [-math.radians(a) for a in rig["elevation_deg"]], ease, index=0)
    if "arm_length_end" in rig:
        animate(tip, "location", frames, [-arm, -rig["arm_length_end"]], ease, index=1)
    return head


def _path(rig, name, col, aim, frames, ease):
    curve = bpy.data.curves.new(f"RIG_{name}_path", "CURVE")
    curve.dimensions = "3D"
    curve.resolution_u = 64
    curve.use_path = True  # Follow Path does nothing at all when this is off
    curve.twist_mode = "Z_UP"
    spline = curve.splines.new("BEZIER")
    points = rig["points"]
    spline.bezier_points.add(len(points) - 1)
    for bp, co in zip(spline.bezier_points, points):
        bp.co = co
        bp.handle_left_type = bp.handle_right_type = "AUTO"
    spline.use_cyclic_u = bool(rig.get("cyclic", False))
    path = new_object(col, f"RIG_{name}_path", data=curve)
    path.hide_render = True

    # The carriage stays at the origin: Follow Path adds its own location on top as an offset.
    carriage = new_object(col, f"RIG_{name}_carriage", display="CUBE", size=0.12)
    con = carriage.constraints.new("FOLLOW_PATH")
    con.name = "Path"
    con.target = path
    con.use_fixed_location = True  # position comes from offset_factor, a fraction of arc length
    if rig.get("look") == "path":
        con.use_curve_follow = True
        con.forward_axis = "TRACK_NEGATIVE_Z"
        con.up_axis = "UP_Y"
    animate(carriage, 'constraints["Path"].offset_factor', frames, rig.get("progress", [0.0, 1.0]), ease)
    return new_object(col, f"RIG_{name}_head", parent=carriage, display="CUBE", size=0.08)


_BUILDERS = {"orbit": _orbit, "dolly": _dolly, "crane": _crane, "path": _path}


def build_rig(rig: dict, fps: float = 24.0) -> dict:
    """Build one rig from a validated spec entry and return the objects that matter."""
    name, col, aim, frames, ease = _common(rig)
    head = _BUILDERS[rig["type"]](rig, name, col, aim, frames, ease)
    if rig.get("look", "aim") == "aim":
        if "screen_up" in rig:
            # Near the zenith a world-Z up vector is undefined, so take "up" from the aim empty instead.
            aim.rotation_mode = "QUATERNION"
            aim.rotation_quaternion = Vector(rig["screen_up"]).to_track_quat("Z", "Y")
        track(head, aim, up_from_target="screen_up" in rig)
    cam = make_camera(col, f"RIG_{name}_cam", head, rig.get("lens", {}))

    focus_value = rig.get("focus", rig["aim"])
    if "focus_to" in rig and isinstance(rig["focus_to"], str):
        focus = new_object(col, f"RIG_{name}_focus", display="CONE", size=0.05)
        follow_object(focus, point_or_object(focus_value)[1], "From")
        follow_object(focus, point_or_object(rig["focus_to"])[1], "To", influence=0.0)
        animate(focus, 'constraints["To"].influence', rig["rack_frames"], [0.0, 1.0], "ease")
    else:
        focus = make_target(col, f"RIG_{name}_focus", focus_value, "CONE", 0.05)
        if "focus_to" in rig:
            for axis in range(3):
                animate(focus, "location", rig["rack_frames"],
                        [focus_value[axis], rig["focus_to"][axis]], "ease", index=axis)
    set_focus(cam, focus, rig.get("fstop"))
    set_guides(cam)

    if rig.get("dolly_zoom"):
        apply_dolly_zoom(cam, aim, frames)
    if "shake" in rig:
        apply_shake(cam, fps=fps, **rig["shake"])
    return {"name": name, "camera": cam, "head": head, "aim": aim, "focus": focus, "frames": frames}


def apply_dolly_zoom(cam, subject, frames) -> None:
    """Bake a focal length on every frame so `subject` keeps its screen size.

    Baked keys are used rather than a driver so the file behaves the same when scripts are disabled.
    """
    scene = bpy.context.scene
    keep = scene.frame_current
    focal0 = cam.data.lens
    distance0 = None
    for frame in range(int(frames[0]), int(frames[1]) + 1):
        scene.frame_set(frame)
        axis = -cam.matrix_world.col[2].xyz.normalized()
        distance = (subject.matrix_world.translation - cam.matrix_world.translation).dot(axis)
        if distance0 is None:
            distance0 = distance
        cam.data.lens = rigmath.dolly_zoom_focal(focal0, distance0, distance)
        cam.data.keyframe_insert("lens", frame=frame)
    scene.frame_set(keep)


# ---------------------------------------------------------------- shake

SHAKE_PREFIX = "SHAKE"


def clear_shake(cam) -> None:
    for path in ("delta_location", "delta_rotation_euler"):
        for index in range(3):
            curve = fcurve(cam, path, index)
            if curve is None:
                continue
            for modifier in [m for m in curve.modifiers if m.name.startswith(SHAKE_PREFIX)]:
                curve.modifiers.remove(modifier)


def apply_shake(cam, fps: float, preset: str, seed: int = 1, amount: float = 1.0, frames=None,
                blend=(0, 0), match_focal_mm: float | None = None) -> list[dict]:
    """Add layered Noise F-modifiers to the camera's delta transforms.

    Delta channels are used so hand animation of the camera stays untouched. The camera must not
    carry an aiming constraint: constraints are evaluated afterwards and would cancel rotation shake.
    match_focal_mm scales rotation by match_focal_mm / lens so a long lens shows the same
    on-screen movement that the preset would give at match_focal_mm.
    """
    blocking = [c.name for c in cam.constraints if c.type in ("TRACK_TO", "DAMPED_TRACK", "LOCKED_TRACK")]
    if blocking:
        raise ValueError(f"{cam.name} has aiming constraints {blocking}; move them to a parent empty first")
    factor = 1.0 if match_focal_mm is None else match_focal_mm / cam.data.lens
    plan = rigmath.plan_shake(preset, fps, seed=seed, amount=amount, rotation_factor=factor)
    clear_shake(cam)
    start = frames[0] if frames else bpy.context.scene.frame_start
    for item in plan:
        curve = fcurve(cam, item["path"], item["index"])
        if curve is None:
            # A Noise modifier on a curve with no keyframes evaluates but is never applied.
            getattr(cam, item["path"])[item["index"]] = 0.0
            cam.keyframe_insert(item["path"], index=item["index"], frame=start)
            curve = fcurve(cam, item["path"], item["index"])
        modifier = curve.modifiers.new("NOISE")
        modifier.name = f"{SHAKE_PREFIX}_{preset}_{item['layer']}"
        modifier.blend_type = "REPLACE"  # adds (noise - 0.5) * strength, centred on the keyed value
        modifier.use_legacy_noise = False
        modifier.depth = 0
        modifier.scale = item["scale"]
        modifier.strength = item["strength"]
        modifier.phase = item["phase"]
        if frames:
            modifier.use_restricted_range = True
            modifier.frame_start, modifier.frame_end = frames
            modifier.blend_in, modifier.blend_out = blend
    return plan


# ---------------------------------------------------------------- hand-off

def bake_camera(cam, first: int, last: int, name: str | None = None):
    """A constraint-free copy of cam with location, rotation and lens keyed on every frame.

    For export to software that does not evaluate Blender constraints or F-modifiers. The rig is untouched.
    """
    scene = bpy.context.scene
    keep = scene.frame_current
    data = cam.data.copy()
    data.animation_data_clear()
    baked = new_object(scene.collection, name or f"{cam.name}_baked", data=data)
    previous = None
    for frame in range(first, last + 1):
        scene.frame_set(frame)
        matrix = cam.matrix_world.copy()
        location, rotation, _ = matrix.decompose()
        euler = rotation.to_euler("XYZ", previous) if previous else rotation.to_euler("XYZ")
        previous = euler
        baked.location, baked.rotation_euler = location, euler
        data.lens = cam.data.lens
        baked.keyframe_insert("location", frame=frame)
        baked.keyframe_insert("rotation_euler", frame=frame)
        data.keyframe_insert("lens", frame=frame)
    scene.frame_set(keep)
    return baked


# ---------------------------------------------------------------- multi-camera

def bind_markers(cuts: list[dict], cameras: dict, scene=None) -> None:
    """Create one camera-bound timeline marker per shot and set the scene range to the cut list.

    cuts: validated {camera, start, end, name?}; cameras: cut camera key -> camera object.
    Existing camera markers are removed; plain (annotation) markers are kept.
    """
    scene = scene or bpy.context.scene
    for marker in [m for m in scene.timeline_markers if m.camera is not None]:
        scene.timeline_markers.remove(marker)
    ordered = sorted(cuts, key=lambda c: c["start"])
    for cut in ordered:
        marker = scene.timeline_markers.new(cut.get("name") or cut["camera"], frame=cut["start"])
        marker.camera = cameras[cut["camera"]]
    scene.frame_start = ordered[0]["start"]
    scene.frame_end = ordered[-1]["end"]
    scene.frame_set(scene.frame_start)


def active_cameras(start: int, end: int, scene=None) -> list[str]:
    """Camera Blender actually selects on each frame."""
    scene = scene or bpy.context.scene
    keep = scene.frame_current
    out = []
    for frame in range(start, end + 1):
        scene.frame_set(frame)
        out.append(scene.camera.name if scene.camera else "")
    scene.frame_set(keep)
    return out


def build_spec(spec: dict) -> dict:
    """Validate and build a whole spec: every rig, then markers for its cut list if it has one."""
    problems = rigmath.validate_spec(spec)
    if problems:
        raise ValueError("invalid rig spec:\n  " + "\n  ".join(problems))
    scene = bpy.context.scene
    fps = spec.get("fps", 24)
    scene.render.fps = int(round(fps))
    scene.render.fps_base = scene.render.fps / fps
    if "resolution" in spec:
        scene.render.resolution_x, scene.render.resolution_y = spec["resolution"]
        scene.render.resolution_percentage = 100
    # Rebuilding deletes the old cameras, which would silently unbind markers made by bind_markers.py.
    rebuilt = {f"RIG_{rig['name']}_cam": rig["name"] for rig in spec["rigs"]}
    bound = [(m, rebuilt[m.camera.name]) for m in scene.timeline_markers if m.camera and m.camera.name in rebuilt]
    built = {rig["name"]: build_rig(rig, fps=fps) for rig in spec["rigs"]}
    for marker, name in bound:
        marker.camera = built[name]["camera"]
    scene.frame_start = int(min(r["frames"][0] for r in spec["rigs"]))
    scene.frame_end = int(max(r["frames"][1] for r in spec["rigs"]))
    scene.camera = built[spec["rigs"][0]["name"]]["camera"]
    if spec.get("safe_areas") == "ebu-r95":
        set_ebu_r95_safe_areas(scene)
    if spec.get("cuts"):
        cameras = {name: item["camera"] for name, item in built.items()}
        errors, _ = rigmath.validate_cuts(spec["cuts"], set(cameras), spec.get("min_shot_frames", 12))
        if errors:
            raise ValueError("invalid cut list:\n  " + "\n  ".join(errors))
        bind_markers(spec["cuts"], cameras, scene)
    settle()
    return built
