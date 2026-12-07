---
name: 3d-modeling
description: 3D modeling for printing — create printable STL models of real parts from a name/part number, photos with measurements, existing models found online, or messy 3D scans (merge scan pieces, denoise, close holes, smooth, rebuild repeating patterns, check against photos, optimize triangle count, orient for the printer bed). Use for any task about STL/STEP files, scans, replacement/blank plugs, spare parts, CadQuery models, mesh repair, Tinkercad/slicer-ready files.
---

---
name: 3d-modeling
description: 3D modeling for printing — create printable STL models of real parts from a name/part number, photos with measurements, existing 3D models found online, or messy 3D scans (merge several scan pieces, denoise, close holes, smooth, rebuild repeating patterns, check against photos, optimize triangle count, orient for the printer bed). Use for any task about STL/STEP files, scans, replacement/blank plugs, car/appliance spare parts, CadQuery models, mesh repair, Tinkercad/slicer-ready files.
---

# Skill "3D Modeling" (version 1.0, 2026-10-07)

Canonical file: `F:\!GEC\Claude skills\3D_Modeling.md` (edit here). A pointer copy for invoking from any chat lives in
`%USERPROFILE%\.claude\skills\3d-modeling\SKILL.md`. Reusable code: `F:\!GEC\Claude skills\3D_Modeling_scripts\`.
Master index of all 3D skills (search, modelling, scans, cost calculation, printing): `F:\!GEC\Claude skills\3D_Skills.md`.
Owner: Oleg Gridin (GEC Engineering / TechnoLab). The user writes in Russian — reply in Russian, keep this file in English.
After every improvement of the method, update this file and bump the version.

## What this skill does
Turns any of these inputs into a clean, watertight, print-ready STL (plus optional STEP / source script):
1. A part name or OEM part number (search the web for an existing model, otherwise model it).
2. Photos with a comment per photo and measurements (diameters, distances, thickness) — build a parametric model.
3. Existing 3D models found online — fit them to real measurements.
4. 3D scans (often several partial, noisy pieces): align, merge, denoise, repair, regularize, optimize.
5. Verify the result against the photos / scans and the printer's build volume.

## Project folder convention
`F:\!GEC\3D_models\<Make>_<Model>_<Years>_<Part-description>_<PartNo>\` with subfolders
`scans\` (originals, never edited), `photos\`, `work\` (intermediate files), `out\` (deliverables; older versions go to `out\v1`, `out\v2`…),
and the Python scripts at the folder root (`step1_...py`). Keep scripts so any step can be re-run after the user's corrections.
Deliverable names: `<part>_<partno>_v<N>_slicer_full.stl` and `..._tinkercad_lite.stl`.

## Environment (this PC, Windows)
- Use `py -3.12` (Python 3.11 has none of the libraries). Installed: cadquery, trimesh, numpy, scipy, shapely, manifold3d,
  matplotlib, rtree, fast-simplification, scikit-image, pymeshfix 0.18, embreex. No open3d / pymeshlab.
- Shell is Git Bash: use forward slashes, quote paths with `!` (e.g. `"F:/!GEC/3D_models"`).
- Scratch files go to the session scratchpad; deliverables only into the project folder.

## Workflow A — part from name / part number / photo (no scan)
1. Read the photo: identify the part, side (left/right), vehicle/appliance, any numbers stamped on it (OEM numbers on car plastics
   are a goldmine: e.g. `7M3 853 683`). Zoom into the number photos.
2. Search (WebSearch, then WebFetch on result pages). Order: Thingiverse, Printables, MakerWorld, Cults3D, GrabCAD, Sketchfab, STLFinder,
   3DModels.org, forums, parts catalogs, eBay/Amazon listings (for OEM number, fitment, sometimes size).
   - Cults3D, Printables, MakerWorld, STLFinder, eBay, many shops return 403 or a Cloudflare / "are you a bot" check.
     **Never bypass bot checks or CAPTCHAs.** Say so, report what the search snippets showed, and ask the user to open the page / send the file.
   - Listing dimensions are unreliable (often package sizes, vendors disagree). Use only one trustworthy dimension and estimate the rest from the photo.
   - OEM numbers with prefix `0000 …` on shop pages are generic placeholders; the real number is in the parts diagram for the exact model.
3. If no ready model: say it plainly, then model it parametrically in CadQuery (script with named dimensions at the top, easy to re-run).
   When dimensions are only estimated, export **3 size variants** (−1 mm / nominal / +1 mm) for a fit test and ask for measurements
   (caliper, hole size, depth, how it is held — clips/frame). Always tell the user which numbers are estimates.
4. Print material advice for outdoor car parts: PETG, ASA or ABS (not PLA); nylon/PA-CF for fast-spinning parts (fans).

## Workflow B — photos + measurements (the "photo-to-3D" app idea)
Agreed concept (not built yet): a local Python web app where the user adds photos with the "+" button, writes a comment/caption and
measurements per photo (name: value mm), plus a general-notes field and a part name/number field (searched online first).
"Save project" writes `project.json` + photos into a project folder; the user then says the project is ready and Claude reads the
folder and builds the model. No API key needed (Claude reads the folder in the session).
Rules for modelling from such data: measured numbers beat photo scale; photos with a ruler/coin give ±few % scale only;
ask for caliper values for every mating dimension (shaft/hole diameters, key flats, hole spacing); print a test piece before the final.

## Workflow C — scans (the heavy pipeline, proven on the VW Sharan / Ford Galaxy bumper grille 7M3 853 683)
Inputs: several STL scans, possibly noisy, partial, different quality, the same coordinate frame or not.
1. **Inspect**: bounds/extents, component count (`mesh.split`), watertightness, boundary/non-manifold edges. Render shaded previews
   (`render.py`) and cross-sections (`mesh.section`) of each scan. Two scans in one frame: compare with a KD-tree distance (median error).
2. **Repair**: keep components above a face threshold (drops specks), `pymeshfix.MeshFix(...).repair(remove_smallest_components=True)`
   then read `.points`/`.faces`.
3. **Align** partial scans to the main one with ICP (`trimesh.registration.icp`, ~40k samples). Verify by the median distance dropping
   (1.0 → 0.5 mm) and by the centroid shift being plausible. See `step1_repair.py`.
4. **Merge**: cut each piece with `slice_mesh_plane(..., cap=True)`, overlap the pieces by ~16 mm, take the cleaner scan where it exists,
   union with `trimesh.boolean.union(engine='manifold')`. Look at the seam in a render. See `step2_merge.py`.
5. **Understand the part** from sections before cleaning: which features are real (clips, tabs, pins, ribs) and which are scan defects
   (holes, pits, scribbles = non-manifold slivers, wavy edges). Compare with the user's photos (rear/front, stamped numbers).
6. **Voxelize** with vertical ray casting + parity (`vox.py`, embree, 0.4 mm pitch, 150 M voxels in ~3 s).
7. **Unbend** long curved parts (`unbend.py`): fit a smooth spine (e.g. channel-bottom line), resample the volume along arc length with
   `map_coordinates` so the part becomes a near-constant-section extrusion; map mesh vertices back analytically at the end.
   In that straight space everything becomes easy:
   - directional median along the length (binary median = `uniform_filter1d(...) > 0.5`, 40 mm window) straightens wavy rims/edges and
     the channel — but **never over real clip tabs** (exclude them) and use a short window where the profile changes (flared end);
   - height-field top face (normalized Gaussian of the top surface) removes bumps; membrane of the measured good thickness (1.2 mm)
     closes holes in blind cells (fill enclosed holes + close notches in the column mask);
   - for **periodic lattices** do not try to repair the scan cell by cell: build a template from the healthy cells (average of aligned
     hole masks, 4-fold symmetric), fit the lattice (column pitch, row pitch, alternate offset, per-side phase) and regenerate all holes
     (`lattice_fit.py`), clipped by the rim. This gives bars that always meet the rim and each other with smooth joints.
8. **Surface**: Gaussian (σ≈0.9 voxel) on the binary result, `skimage.measure.marching_cubes` at 0.5, map vertices back
   (marching cubes + the mapping may flip orientation — if `volume < 0` call `mesh.invert()`), light Taubin smoothing
   (12 iterations, λ=0.5, ν=−0.53; more iterations round the corners and thin the bars: 15 iterations cost 7 % volume).
9. **Decimate** with `fast_simplification.simplify(target_count=N, agg=5)`, then pymeshfix again to restore watertightness.
10. **QA** (see checklist). Show the user renders/sections comparing scan (red) vs clean (blue).
Pitfalls learned: pymeshfix new API has no `.v/.f` (use `.points/.faces`); the first Taubin attempt shrank thin lattice bars;
a too-aggressive median removed real tabs; band limits that were too wide shaved the channel end — always re-render the whole part
and zoom on the junctions after each change, and look for newly created defects, not only fixed ones.

## Export and print preparation
- Always deliver two files: **slicer_full** (≈300 k triangles, ~15 MB) and **tinkercad_lite** (≈150 k, ~7.5 MB; Tinkercad limit 25 MB).
  Do not inflate triangle counts beyond what the scan resolution supports.
- Check the printer volume and orient: Anycubic Kobra 2 Max ("Cobra 2" in speech) = 420×420×500 mm. A 510 mm long curved part fits
  when yawed ~46° along the diagonal (390×387 mm footprint). Search yaw/pitch numerically over the real mesh, keep ≥15 mm margin,
  place on the bed centre with min z = 0. Mention supports/orientation trade-offs (decorative side down vs lattice on the bed).
- Parts longer than the bed: split with alignment pins. Ask for the bed size first.
- Bambu Lab A1 prints go through the separate `3d-print` skill.

## QA checklist (run before every delivery)
- `is_watertight`, `is_winding_consistent`, single body (`split` → 1), positive volume, `euler_number` consistent with the expected number of
  through-holes (each lattice cell adds one handle; unexpected extras = pinholes).
- Bounding box vs bed; minimum wall ≥ 3 perimeters of the nozzle (1.2 mm for a 0.4 nozzle).
- Deviation from the scan (`cKDTree` on sampled points): report median / p95 / p99 (target ≈0.4 / 0.8 / 1.3 mm).
- Render whole part + zooms (seam, junctions, tabs, edges); compare cross-sections scan vs result.
- File sizes and triangle counts of every variant; old versions moved to `out\vN`.

## Communication rules
- Report plainly what was found and what was not (blocked sites, estimated dimensions). Do not claim verification that was not done
  (e.g. "opened in Tinkercad" — only the user can do that).
- Give the user the files with a short table (file, triangles, MB, purpose) and the open questions (printer bed, side, material).
- Take the user's marked-up screenshots literally: cyan = defect, green = desired look; fix the cause (not only the symptom)
  and mention anything that changed besides the requested fix.
- Ask for missing measurements instead of guessing when a fit matters.

## Change log
- 1.0 (2026-10-07): created from the work on the Kia Niro door-handle blank (parametric plug), the Stihl fan wheel search,
  the photo-to-3D app concept and the Sharan/Galaxy bumper grille scan reconstruction (v1–v3).
