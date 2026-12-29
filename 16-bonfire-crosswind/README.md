# Crosswind · Astra

`Crosswind_1080p.mp4` is the silent 8-second master. Keep `volumes/` beside `Crosswind.blend`. Scrub the scene in Blender 5.2: frames 1–240, strongest crosswind around 116, spark fan around 146. The viewport is a modeling preview. Use Cycles to see the native fire.

## Reproduce the finished shot

The locked camera allows Cycles to trace light transport on the wood and beach once per light. Blender GPU compute then marches the animated flame and smoke grids up to the first ray-traced surface. The finishing pass recombines the light contributions for each frame, projects the ember paths with shutter trails, and adds heat distortion, halation, color and grain. Blender's standard Render Animation uses a native volume shader and its own color management instead, so it will not match the final grade.

Use a fresh output name. These commands assume the local Flatpak Blender, HIP runtime, FFmpeg, Python 3, NumPy and OpenCV. Intermediate frames use `/tmp/crosswind_astra/`. Keep the camera locked for this workflow: projection and depth calibration in `volume.py` and `finish.py` are specific to the supplied shot. The light positions, camera, ember paths and timing must agree with `maps/lighting.npz` and the scene.

```sh
cd /home/lukehadzic/bonfire_astra
sh scripts/movie.sh --rebuild-lighting /tmp/Crosswind_copy.mp4
python3 scripts/verify.py /tmp/Crosswind_copy.mp4
```

## Rebuild the scene from scratch

Work in an empty copy containing just `scripts/` to avoid changing the original. Don't run two cache builds at once. `stack.py` drops loose timber onto anchored supports using Bullet. `plume.py` evolves fuel, temperature and soot on a 336 × 192 × 312 grid and tracks embers in the flow. `cache.py` exports 240 paired OpenVDB grids. `lighting.py` requires an empty destination for the permanent sequence and enough free space.

```sh
sh scripts/blender.sh --python "$PWD/scripts/stack.py"
sh scripts/blender.sh --python "$PWD/scripts/plume.py" -- bake
python3 scripts/motion.py bake
sh scripts/blender.sh --python "$PWD/scripts/cache.py" -- 240
OPENBLAS_NUM_THREADS=1 python3 scripts/lighting.py
sh scripts/blender.sh --python "$PWD/scripts/build.py" -- Crosswind.blend
```
