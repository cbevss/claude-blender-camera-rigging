# Quality control

## Automated, every frame (`rig_check.py`)

| Check | Default limit | Severity | Basis |
|---|---|---|---|
| Roll of the rig head (skipped within 5 degrees of vertical) | 0.5 degrees | error | About 17 px of slope across a 1920 px frame |
| Aim point inside frame (rigs with an aiming constraint) | 5 % margin | error | |
| Subject bounding box inside frame and crops | 5 % margin | error | |
| Distance from camera to mesh | 0.05 m | error | Matches the builder's near clip |
| Line of sight to the aim point, or to the subject's centre when the head is not aimed | no other rendered object | error | Needs `--subject` |
| Pan speed | 1/7 frame width per second | warning | RED's guideline for judder at 24 fps, 180 degrees |
| Focal length | 14 to 200 mm | warning | Catches unit mistakes and runaway dolly zooms |

`--strict` turns warnings into failures. `--limits` takes a file shaped like `templates/rig-limits.json`; change a limit only with the reason written in the brief.

`--subject` accepts a mesh, a parent (its children are included, as in imported product files) or a collection. A name with no renderable geometry, such as a collection-instance empty, is an error rather than a silent pass: name the meshes or make the instance real.

Pan speed counts frame widths whatever the direction of the turn. In a 9:16 master a tilt therefore scores 1.78 times what it would against the frame height; allow for that before slowing a vertical move.

What the numbers do not cover: the roll check reads the head, so shake roll is excluded on purpose; the subject test uses bounding boxes, which are conservative for irregular shapes; occlusion is one ray to the aim point, so a post crossing the product beside that point passes; a camera inside a closed mesh is not detected (only distance to its surface is).

## By eye, on the frame strip

- [ ] The subject reads at first, middle and last frame.
- [ ] Verticals of the product are as intended (level head plus shift, or deliberate tilt).
- [ ] Nothing bright or high-contrast grazes the frame edge.
- [ ] Background objects do not merge with the subject's outline at the hero frame.
- [ ] The hero frame holds in every delivery crop.

## On the moving shot

- [ ] Starts and ends are either at rest or deliberately in motion into the cut.
- [ ] No visible strobing on verticals during pans.
- [ ] Shake is felt and not watched; product text stays legible.
- [ ] Each cut changes angle or size enough not to read as a jump.
- [ ] Focus lands on the intended object on the intended frame.

## File hygiene

- [ ] One collection per rig, no `.001` objects.
- [ ] Camera local transform is zero; only delta channels carry shake.
- [ ] Marker list matches the cut list; no camera disabled for render.
- [ ] Spec, cut list and limits saved next to the shot so it can be rebuilt.
