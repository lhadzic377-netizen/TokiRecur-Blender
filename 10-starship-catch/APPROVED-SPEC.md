# Starship tower catch: 4K ray-traced film

A 20-second film of the Starship **upper stage** (Ship 42, the one in your first image) being caught by the tower on November 14, 2026. The pad below is empty, with no booster, as on the day.

## 1. Save the horse, then start blank
- `ask-darios-horse/blender/darios-horse.blend` has no unsaved changes. I'll save it again and confirm it on disk before touching anything.
- I'll then open an empty file in your Blender window and save it as `starship-catch/starship-catch.blend`. If that drops my connection to Blender, I'll ask you to click **Start MCP Server**.
- Your three reference images get copied into the project, because the originals are temporary.

## 2. What gets modelled (real scale, 1 unit = 1 m)

| Part | Detail |
|---|---|
| **Starship** | 52 m tall, 9 m wide. Stainless steel rings with weld seams and slight panel waviness. Black hexagonal heat tiles as real geometry, with gaps, colour variation and re-entry scorching. Two forward and two aft flaps with hinges, two catch fittings below the forward flaps, payload door outline, "42" marking |
| **Engines** | Six Raptor 3s: three sea-level in the centre, three vacuum around them, with bells and plumbing. Only the centre three fire, and they gimbal |
| **Tower** | 146 m lattice of columns, cross-bracing, platforms, railings, ladders, cable runs, pulleys, the lower service arm and the top mast |
| **Chopsticks** | Two truss arms on a carriage, with hinges, hydraulic cylinders, landing rails and bumpers. Rigged to swing and to absorb the load |
| **Site** | Launch mount, concrete pad, tank farm, floodlights, roads, coastal marsh, tidal channels, Gulf water, grass and shrubs in the foreground |

Where no dimension is published (arm length, truss spacing, flap outline), I'll measure from your photos. It will be a close visual match, not an engineering replica.

## 3. Look
- **Light:** low golden sun, haze and thin cloud, matching your second image. The real catch was at 3:20 pm; golden hour looks better on steel and makes the flame stand out.
- **Exhaust:** volumetric flame with a bright core, shock diamonds and an orange outer flame, lighting the ship and tower for real.
- **Smoke:** simulated steam and dust spreading over the pad, with heat shimmer near the engines.

## 4. The action, at real speed
The engine timing follows SpaceX's published sequence, second for second.

| Film time | Event | Shot |
|---|---|---|
| 0–5 s | Ship falls belly-first. Three engines light at 1 s, flip starts at 3 s | **A.** Wide across the marsh and water (like image 3) |
| 5–9.5 s | Drops to two engines at 6 s and slides in, tilted, towards the tower | **B.** Long lens from the ground (like image 1) |
| 9.5–15 s | One engine at 12 s. Arms close, fittings land on the rails at 13 s, engine cuts | **C.** Aerial at arm height (like image 2) |
| 15–20 s | Arms dip and settle, the ship sways gently, steam drifts | **D.** Slow pull-back to the final hero view |

## 5. Render settings

| Setting | Value |
|---|---|
| Engine | Cycles path tracing with AMD hardware ray tracing |
| Resolution | 3840 × 2160, no upscaling, no generated in-between frames |
| Frames | 480 at 24 fps |
| Samples | Up to 512 per pixel, noise threshold 0.01 |
| Light bounces | 12 total, 8 glossy, 12 transmission, 2 volume |
| Motion blur and depth of field | On, 180° shutter |
| Denoising | OpenImageDenoise, highest quality |
| Frame files | 16-bit half-float EXR, so colour can be adjusted without re-rendering |
| Finished video | ProRes 422 HQ master, plus a high-quality H.264 MP4 that plays anywhere |

The film is silent. Sound isn't included unless you ask for it.

## 6. Render time
- **CPU baseline:** your Rome scenes took 61 to 87 seconds per 4K frame at 28 samples. Scaled to 512 samples and 480 frames, that is roughly **6 to 9 days on the CPU**, before smoke is counted. Stopping early on clean pixels would shorten it.
- **GPU:** the Blender you have open is sandboxed and can't see your Radeon 8060S. Launched outside the sandbox, the same install does detect it. I haven't test-rendered on it yet, so I don't have a GPU time.
- **Therefore:** you keep the open window for viewing and editing, and a separate background Blender does the rendering. Nothing new gets installed.

## 7. Order of work
1. Save the horse, create the blank file, and run a short GPU test render.
2. Model the ship, tower, arms and site, checking each against your photos.
3. Add materials, lighting, rig, animation, flame and smoke.
4. **Checkpoint with you:** one finished 4K still per shot, a low-resolution preview of the full 20 seconds, and the measured total render time. I expect to need about 1 to 2 hours to get here; the smoke simulation is the least certain part.
5. After your go-ahead, render all 480 frames. It can resume after an interruption, keeps the PC awake, and continues if this app closes. The PC will be slower meanwhile.
6. Assemble the videos and check them.

If the measured time is too long, I'll show you the options at the checkpoint. I won't lower the quality without asking.

## 8. Checks before I call it done
- Ship and tower dimensions measured against the figures above.
- Fittings sit on the rails at contact, with no parts passing through each other in any frame of the catch.
- Engine events land on the right frames.
- All 480 frames present, full size, with no black or corrupt frames.
- Consecutive frames compared for flicker, and every shot watched through.
- Final files confirmed as 3840 × 2160, 24 fps, 20 seconds.

## 9. Disk space
Your drive is 98% full, with 53 GB free. I'll cap this project at **35 GB** (smoke data, frames and videos) and stop if free space falls below 15 GB. I won't delete any of your files.

## 10. What you get, in `starship-catch/`
- `starship-catch.blend`, fully editable
- `renders/starship-catch-4k-master.mov` and `renders/starship-catch-4k.mp4`
- Four 4K stills
- The EXR frames, which you can delete once you're happy
- The build scripts and a short README

## Choices to change now if you disagree
1. Upper stage only, not the booster.
2. Golden-hour light, not the real mid-afternoon light or dusk.
3. 20 seconds in four shots, not one continuous take.
