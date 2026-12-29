# Starship catch | Ship 42

Open `starship-catch.blend` in Blender 5.2. The scene starts on the catch at frame 313. `review.blend` is the snapshot used for the checkpoint, independent of subsequent edits in the window. Keep `cache/fluid-catch-v2/` alongside the project. The three input photographs are packed and also stored in `references/`. The separate horse file is unchanged.

## Shot map

The 20-second film is silent, with 480 frames at 24 fps. The four cameras are bound to timeline markers:

| Frames | Shot | 4K review frame |
|---|---|---|
| 1–120 | Across the water, ignition at 25, flip starts at 73 | 93 |
| 121–228 | Ground telephoto, down to two engines at 145 | 153 |
| 229–360 | Aerial, one engine at 289, contact and cutoff at 313 | 313 |
| 361–480 | Pull-back over the marsh | 468 |

The upper stage has a 52 m hull, 9 m nominal diameter, 8,279 individual tile prisms, four flaps and six engines. The 146 m tower lattice carries the arms and a separate mast. This is a visual reconstruction, not an engineering or flight-dynamics simulation. The thermal wake uses animated refraction. The gas cache has 480 frames each of data, noise and configuration.

## Review

- `renders/stills/`: linear half-float EXRs and display PNGs.
- `preview/starship-catch-preview.mp4`: all 480 frames at 640 × 360. `preview/starship-catch-storyboard.jpg` samples each second.
- `cache/validation.json` and `cache/clearance.json`: scene checks and frame-by-frame ship/tower surface intersection tests. The clearance check excludes exhaust, permits tangential contact within 0.05 mm, and measures both plates against their rails.
- `cache/checkpoint-stills.json`: individual timings, not a guarantee for all 480 frames.

## Local commands

Run from `/home/lukehadzic/starship-catch`. `scripts/blender.sh` uses the installed Blender binary with host ROCm libraries, because the Flatpak window cannot see the HIP device. A background process does the path tracing on the Radeon 8060S. The scripts use this project's absolute path.

```bash
bash scripts/blender.sh validate_scene.py
bash scripts/blender.sh clearance.py
bash scripts/blender.sh render_checkpoint.py
python3 scripts/check_stills.py
bash scripts/blender.sh render_preview.py
python3 scripts/analyze_preview.py
bash scripts/encode_preview.sh
```

Use a fresh output directory if the scene changes, since the renderers resume completed frames. To regenerate a new scene **without replacing the editable file**, use an unused `FLUID_TAG` and `BUILD_PATH`:

```bash
FLUID_BAKE=1 FLUID_RESOLUTION=64 FLUID_END=480 FLUID_TAG=rebake01 \
BUILD_PATH=/home/lukehadzic/starship-catch/rebuild01.blend \
bash scripts/blender.sh build_scene.py
```

## Approved final render

The final renderer uses native UHD with up to 512 samples, adaptive threshold 0.01, 12 bounces (8 glossy, 12 transmission, 2 volume), 180° shutter, depth of field, HIPRT and high-quality OpenImageDenoise. Cycles uses biased volume integration with 128 maximum steps. The 35 GB project cap and 15 GiB free-space floor include headroom for in-progress files.

`bash scripts/start_film.sh` starts or resumes the approved snapshot as the transient user service `starship-catch-film.service`. The service holds a sleep inhibitor while running. It survives closing Droid, but not a power-off or a full logout. After a restart, run the same command again. To stop it safely, use `systemctl --user stop starship-catch-film.service`.

Read `cache/film-status.txt`, `cache/final-progress.json` and `cache/film.log` for the current stage, last completed frame and render log. The launcher checks the hash of `review.blend` before using any saved frames. This prevents mixing edits from the interactive scene with the approved shot sequence.

`render_final.py` checks the pixels of each 4K EXR, including resumed frames. The four identical full-setting checkpoint frames are reused. Completed files go under `renders/frames/` using atomic renames. `encode_final.sh` applies Blender's Khronos PBR Neutral transform and streams 16-bit RGB to FFmpeg without retaining another 480-frame sequence. It checks the silent ProRes 422 HQ and H.264 exports with ffprobe and fully decodes both. `verify_movie.py` checks consecutive frames for flashes and generates contact sheets for visual inspection. The two final outputs are `renders/starship-catch-4k-master.mov` and `renders/starship-catch-4k.mp4`.
