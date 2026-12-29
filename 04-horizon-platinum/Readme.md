# Horizon | Platinum

The seven-shot film runs 42 seconds at 48 fps. The **Spirit** shot begins at 00:18, followed at 00:23 by the complete formation. The existing stereo mix from Horizon is retained.

`Platinum.blend` has an editable ocean stage and a linked Final cut. Keep the 4K `Platinum.mp4` alongside the project, with the three audio files in the parent Horizon folder. The Final cut uses the stereo master; both alternate sound strips are muted.

The stage uses the original Horizon aircraft, two helicopters, the five collections from ReferenceFleet-Cirrus and a revised deck and island. The center propeller aircraft and its spinners are not part of the new formation. The ten distinct fixed-wing aircraft fly with two helicopters; the deck holds another sixteen parked models.

The external GPU pass shades the rendered geometry using the new cloud panorama, ocean spectra, sunlight, shadow maps, deck material, motion blur, reflections and tone mapping. Blender's Ocean modifier is the working surface, not a pixel-identical copy of that pass. The GPU source reads caches and paint maps in the surrounding LightningStudio tree. Rebuilding the Blender scene alone will not update the finished movie.
