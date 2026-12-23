# Compatibility

| Item | Status | Notes |
|---|---|---|
| Blender 5.3.1, Windows 11, background mode | Tested | Builders, shake, markers, checks, baking, Cycles CPU rendering |
| Calculator, validators, contact sheets on Python 3.13 with Pillow | Tested | |
| Blender 5.0 to 5.2 | Documented, not tested | Same slotted-action API; `action.fcurves` is gone from 5.0 |
| Blender 4.4 and 4.5 LTS | Documented, not tested | Slotted actions and the current Noise properties are in their API reference. EEVEE is `BLENDER_EEVEE_NEXT`; `rig_build.py --engine EEVEE` falls back to it |
| Blender 4.2 LTS and earlier | Documented, not tested | Not supported: no slotted actions (`strip.channelbag`), and FModifierNoise has no `use_legacy_noise` or `roughness`, so the noise calibration here does not apply |
| Linux and macOS with Blender | Conceptual | Scripts use `pathlib` and no shell syntax |
| `rig_build.py --engine EEVEE` | Documented, not tested | Only Cycles CPU was rendered here |
| Noise calibration under motion blur sub-frames | Conceptual | Noise is continuous in time; blur strength was not measured |
| Opening a rigged file on a render farm | Conceptual | Rigs use native constraints and modifiers only |
| glTF export of a baked camera | Conceptual | Baked matrices were tested; no export was made |

## Differences that bite when porting

| Change | Version | Effect |
|---|---|---|
| Actions gained slots; assigning an action may not pick a slot | 4.4 | Set `animation_data.action_slot` after assigning |
| `Action.fcurves`, `.groups`, `.id_root` removed | 5.0 | Use the channelbag |
| `anim_utils.action_get_channelbag_for_slot` | 5.0 | Not in the 4.4 or 4.5 API reference; walk layers and strips there, as `riglib.channelbag` does |
| `BLENDER_EEVEE_NEXT` renamed to `BLENDER_EEVEE` | 5.0 | Engine assignment raises on the wrong name |
| New Noise algorithm, `use_legacy_noise` to restore the old | 4.4 | Range and rms differ: strength values tuned on the old noise give roughly 60 to 80 % of the movement on the new |
