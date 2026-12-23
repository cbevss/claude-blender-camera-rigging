# Changelog

All notable changes to this project are documented here. The format follows [Keep a Changelog](https://keepachangelog.com/).

## [1.0.0] - 2026-12-22

### Added

- Orbit, dolly, crane and follow-path rig builders driven by a JSON spec that rejects unknown keys, with look-at, locked and along-path aiming, overhead `screen_up` and baked dolly zoom.
- Focus targets with rack focus between points or moving objects.
- Layered Noise-modifier shake presets calibrated in hertz and degrees, with apply, clear and plan modes.
- Cut-list to camera-marker binder that verifies the camera used on every frame; rebuilding a rig keeps its markers bound.
- Per-frame shot check for roll, pan speed, framing, delivery crops, clearance, line of sight and focal length.
- Sensor, field-of-view, framing, dolly-zoom, crane and noise calculator.
- Contact-sheet and GIF assembly with safe-area and crop overlays.
- Camera baking for hand-off to software without constraints.
- References, three example tiers with a generated set, templates and tests.
