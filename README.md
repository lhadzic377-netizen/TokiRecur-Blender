# TokiRecur-Blender

Code, build scripts, shaders, audio synthesis, and documentation for Blender 5.2 projects built on this workstation, starting with **Skyline: Arena** (the 25-aircraft airshow) through **Below the Swell**.

Large `.blend` scene files, rendered media, OpenVDB/NumPy caches, and texture maps are not committed to Git (26 `.blend` files total 3.10 GB; several exceed GitHub's 100 MB per-file limit). Every `.blend` scene is cataloged in [`SCENES.md`](SCENES.md).

## Projects (chronological)

| # | Folder | Date | Project | `.blend` scenes |
|---|---|---|---|---|
| 01 | [`01-skyline-arena`](01-skyline-arena/) | 2026-12-12 | **Skyline: Arena** — 25-aircraft airshow (5× F-35, Su-57, J-20, Typhoon, Rafale), 48 fps, 4K, 164.6 s, synced to *The Great Arena* | `Arena.blend` |
| 02 | [`02-reference-fleet`](02-reference-fleet/) | 2026-12-13 | **Reference Fleet & Cirrus** — Procedural reference aircraft fleet and Cirrus jet | `ReferenceFleet.blend`, `ReferenceFleet-Cirrus.blend`, `Cirrus.blend` |
| 03 | [`03-horizon`](03-horizon/) | 2026-12-13 | **Horizon** — Carrier deck, ocean stage, and Cascade Range terrain | `CascadeRange.blend`, `Horizon.blend` |
| 04 | [`04-horizon-platinum`](04-horizon-platinum/) | 2026-12-14 | **Horizon: Platinum** — 42 s 48 fps carrier/formation cut with custom atmosphere and water shading | `Platinum.blend` |
| 05 | [`05-starbase`](05-starbase/) | 2026-12-14 | **Starbase** — Procedural rocket stack, launch pad, ground cloud and venting volumes | `Starbase.blend` |
| 06 | [`06-starbase-ascent`](06-starbase-ascent/) | 2026-12-14 | **Starbase: Ascent** — Animated launch sequence with plates, LUT, shading, and sound | `Ascent.blend` |
| 07 | [`07-foundry-kiln-06`](07-foundry-kiln-06/) | 2026-12-14 | **Foundry: Kiln-06** — Procedural industrial mech/robot build and foundry yard | `Kiln-06.blend`, `Kiln-06-Model.blend` |
| 08 | [`08-foundry-kiln-06-mkii`](08-foundry-kiln-06-mkii/) | 2026-12-14 | **Foundry: Kiln-06 MkII** — Upgraded Kiln-06 with enamel/rain/relief shaders and finer details | `Kiln-06-II.blend`, `Kiln-06-II-Model.blend` |
| 09 | [`09-ask-darios-horse`](09-ask-darios-horse/) | 2026-12-22 | **Ask Dario's Horse** — Sculpted/rigged bay horse + companion Vite web app | `blender/darios-horse.blend` |
| 10 | [`10-starship-catch`](10-starship-catch/) | 2026-12-22 | **Starship Catch (Ship 42)** — 20 s 4K ray-traced tower catch film with fluid/plume sim | `starship-catch.blend`, `review.blend`, `seated.blend`, `candidate.blend` |
| 11 | [`11-stormbreaker`](11-stormbreaker/) | 2026-12-27 | **Stormbreaker** — Procedural scene, sparks, and Cycles render pipeline | `stormbreaker.blend` |
| 12 | [`12-stormbreaker-astra`](12-stormbreaker-astra/) | 2026-12-27 | **Stormbreaker: Astra** — Variant scene with custom ion FX and movie pipeline | `Stormbreaker_Astra.blend` |
| 13 | [`13-leaf-drip-after-rain`](13-leaf-drip-after-rain/) | 2026-12-28 | **After Rain (Leaf Drip)** — Macro leaf and raindrop simulation | `After_Rain.blend` |
| 14 | [`14-leaf-drip-first-light`](14-leaf-drip-first-light/) | 2026-12-28 | **First Light (Leaf Drip Opus)** — High-detail leaf geometry and water solver | `First_Light.blend` |
| 15 | [`15-bonfire-ember-shore`](15-bonfire-ember-shore/) | 2026-12-28 | **Ember Shore (Bonfire Opus)** — Physics-settled log stack and procedural bonfire | `Ember_Shore.blend` |
| 16 | [`16-bonfire-crosswind`](16-bonfire-crosswind/) | 2026-12-28 | **Crosswind (Bonfire Astra)** — 240-frame OpenVDB plume sim with locked-camera relighting | `Crosswind.blend` |
| 17 | [`17-below-the-swell`](17-below-the-swell/) | 2026-12-29 | **Below the Swell (v1 & v2)** — 24 s first-person storm dive through goggles with great white shark scare, post pipeline, and procedural sound | `Below_the_Swell.blend`, `Below_the_Swell_v2.blend` |

## Scope and notes

- Starts strictly at **Skyline: Arena** (the 25-jet airshow). Earlier projects (`oak_tree_highpoly`, `LamboScene`, `AIbubbleTOki`, `jetengine_build`, `a320`, `blender-rome-city`, `gladiator-sim`, `Lightning-II`, `Blackout` / `Afterburn` / `Slipstream` / `TwoClicks`, and the earlier 5-jet `Skyline` airshow) are excluded.
- External downloaded projects (e.g. `Downloads/the-ice-v6`, Voyager's open *The Ice* project) and texture/app bundle `.blend` files are excluded.
- Some `LightningStudio` scripts reference sibling local directories and runtime dependencies not included here:
  - `01-skyline-arena/flight.py` imports `show.py` and `01-skyline-arena/render.py` executes `sky.py` from the parent `Skyline/` folder; `render.py` also reads `Blackout/py` (`moderngl`) and `Blackout/Full3D`.
  - `01-skyline-arena/audiomap.json` references a locally supplied music file (*The Great Arena* by OneCinematicStudio).
  - `03-horizon` and `04-horizon-platinum` reference `Blackout/py` (`moderngl`) and shared terrain/map caches.
  - `06-starbase-ascent` references `Starbase/Ascent/lib` (OpenEXR) and `Blackout/py`.
  - `08-foundry-kiln-06-mkii/yard.py` references `Starbase/Gulf_dawn.hdr`.
  - `17-below-the-swell/scripts/post.py` expects `OpenEXR` in `../pylib`.
- Scripts are kept verbatim from each project directory (including original workstation paths) so nothing is silently altered.
- Environment: Blender 5.2.0 LTS (Flatpak on Linux), Python 3.13, AMD ROCm HIP (`blender.sh` wrappers).
