"""Rig landmarks for Blender, plus skin weights and blink offsets for the high-poly mesh."""
import numpy as np
from multiprocessing import Pool
import horse_field as H
from bake import skin_weights, blink_shape
if __name__ == "__main__":
    np.savez("cache/rig_points.npz", **{k: getattr(H, k) for k in ("HU","HV","POLL","EAR_BASE","EAR_H","EAR_L","EYE_C","EYE_N","EYE_A","EYE_B")})
    V = np.load("cache/high.npz")["V"].astype(float)
    with Pool(28) as pool:
        W = np.concatenate(pool.map(skin_weights, [V[i:i+9000] for i in range(0, len(V), 9000)]))
    np.savez("cache/high_rig.npz", W=W.astype(np.float32), B=blink_shape(V).astype(np.float32))
