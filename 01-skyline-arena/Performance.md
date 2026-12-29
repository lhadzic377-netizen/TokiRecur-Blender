# SKYLINE / ARENA

A 48 fps performance made for the full supplied recording of **The Great Arena** by OneCinematicStudio. No previous score, dialogue or combat effects. The sound mix leaves the original music at its recorded tempo and layers a separate stereo aircraft track underneath. The MP3 decodes to 164.592 seconds. The complete film lasts 7,901 frames (164.604 seconds), with silence padding the final fraction of one frame.

## Musical cue sheet

| Start | Passage | Choreography |
|---|---|---|
| 0:00 | Above the clouds | Unhurried reveal, then smoke opens on the second bar. The V progressively levels. |
| 0:10.854 | Inverted line | All five invert on the early break, hold, then return upright. |
| 0:20.438 | Twin screws | Two nested rolling pairs exchange places around the center aircraft on the rise near 23 seconds. |
| 0:30.021 | The cascade | The roll travels across the group instead of hitting every jet on the same frame. |
| 0:37.250 | Halo | The percussion surge starts the large vertical figure. The team crowns the five concentric rings together. |
| 0:49.229 | Diamond bank | A quieter arc brings the wings and underlying ridges into view. |
| 0:58.833 | Braided silk | Five displaced waves and overlapping trails. |
| 1:08.438 | Crown burst | The pattern expands radially against the mountain skyline. |
| 1:18.021 | Rejoin | The original five gather on a rising arc. |
| 1:27.625 | Twenty-five | Five mixed groups enter the wide shot, with five F-35s, five Su-57s, five J-20s, five Typhoons and five Rafales. |
| 1:37.229 | The lattice | The formation straightens into staggered ranks viewed from above. |
| 1:46.833 | Rolling thunder | A center-out roll in waves. Smoke stops on the 1:52 drop. |
| 1:56.458 | Five fans | Five groups spread on the 1:57 surge, with the lead trails tracing the break. |
| 2:06.042 | Salute | The original five climb back into clear sky. |
| 2:15.646 | White signature | Five writers share the flowing lowercase `tokirecur`. The underline finishes near the 2:40 drop. The word remains visible to the end. |

## Files

- `Arena.mp4` is the native 3840 × 2160 master. `Arena-1080.mp4` is the smaller full-show version. `TwentyFive.mp4` and `WhiteSignature.mp4` are separate 4K excerpts.
- Keep `Arena.blend`, `Arena.mp4`, `Arena.wav`, `Jets.wav` and `The Great Arena.wav` together. The Blender **Full show** scene links the master picture and soundtrack. For remixing, mute Arena and enable the two individual sound strips.
- **25 aircraft** is the editable Blender stage, with the five original airframes, four linked copies per type, keyed cameras, white stroke guides and the same Skyline terrain. The GPU renderer uses the original external terrain mesh and atmospheric shaders. It adds plume breakup, motion blur, reflections and final lighting. The Blender preview is not the final shading pass.
- `audiomap.json` stores the measured music grid. `flight.py` bakes the animation, `audio.py` generates the synchronized mix and `render.py master` renders the picture using project-local data and the surrounding Skyline and Blackout assets. Blender edits do not automatically regenerate those caches.
- These are choreographed cinematic shots, not a physical simulation. Camera cuts separate the main figures; the four shots of the 25-jet performance use a single continuous flight timeline. The lettering uses projected lines at different depths, not a text overlay. Audio checks were numerical rather than a listening session.
