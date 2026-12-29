# Ask Dario's Horse

A 3D bay horse that nods for yes and shakes his head for no.

## Site

```sh
cd site
npm install
npm run dev       # work on it
npm run build     # static files in site/dist, host them anywhere
```

- `src/answer.js` picks the answer. It hashes the question, so the same question always gets the same answer. Nothing is sent to a server.
- `src/horse.js` loads the model, lights it and plays the gestures.
- `src/main.js` runs the form.

## Horse

`blender/darios-horse.blend` holds the high-poly sculpt, the web mesh (hidden), hair, eyes, rig and the `Idle`, `Yes` and `No` actions.

To rebuild from scratch, run from `blender/`:

1. `python3 build_mesh.py cache/high.npz 1.0`, then `python3 color_high.py cache/high.npz`
2. In Blender: `load_coloured` from `scene_draft.py`, then `build` from `make_web_mesh.py`
3. `python3 bake.py normals`, then `set_normals` from `make_web_mesh.py` in Blender
4. `python3 hair.py`, `python3 rig_data.py`, `python3 bake.py maps`
5. In Blender: `build` from `assemble.py`, then export the rig, web mesh, eyes and hair to `cache/horse_raw.glb`
6. In `site/`: `npm run model`

The scripts need numpy, scipy, numba and Pillow. The typeface is Familjen Grotesk (OFL, licence in `site/public/font`).
