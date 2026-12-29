"""Drops the wood into a pile with rigid-body physics and saves where each piece comes to rest."""
import json
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix, Vector

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / 'scripts'))
from logshape import centre, radius, shell, specs  # noqa: E402

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
bpy.ops.rigidbody.world_add()
sc.rigidbody_world.point_cache.frame_end = 260
sc.rigidbody_world.substeps_per_frame = 40
sc.rigidbody_world.solver_iterations = 60
bpy.ops.mesh.primitive_plane_add(size=20)
g = bpy.context.object
bpy.ops.rigidbody.object_add(type='PASSIVE')
g.rigid_body.friction = 1.0
def beads(s, m):
    u = np.linspace(.01, .99, 40)
    c = centre(s, u) @ m[:3, :3].T + m[:3, 3]
    r = np.array([radius(s, np.full(12, x), np.arange(12) * np.pi / 6).mean() for x in u])
    return c, r


def gap(c, r, placed):
    g = (c[:, 2] - r).min()
    for d, q in placed:
        g = min(g, (np.linalg.norm(c[:, None] - d[None], axis=2) - r[:, None] - q[None]).min())
    return g


def stack():
    """Rests every piece against the ones before it without overlap."""
    placed, out = [], []
    for s in specs():
        roll = Matrix.Rotation(s['roll'], 4, 'Z')
        leaning = abs(s['aim'][2]) > .35
        if leaning:
            foot = np.array(s['at']) - np.array(s['aim']) * s['length'] / 2
            foot[2] = s['r0'] * .9
            flat = -np.array([foot[0], foot[1], 0]) / np.hypot(foot[0], foot[1])
            swirl = np.array([-flat[1], flat[0], 0]) * .16
            best = None
            for tilt in np.radians(np.arange(8, 82, .5)):
                aim = np.array([0, 0, np.cos(tilt)]) + (flat + swirl) * np.sin(tilt)
                aim /= np.linalg.norm(aim)
                rot = (Vector(aim).to_track_quat('Z', 'Y').to_matrix().to_4x4() @ roll)
                m = np.array(Matrix.Translation(foot + aim * s['length'] / 2) @ rot)
                c, r = beads(s, m)
                m[2, 3] -= (c[:, 2] - r).min() - .003
                c, r = beads(s, m)
                if best is not None and gap(c, r, placed) < .014:
                    break
                best = m
        else:
            rot = Vector(s['aim']).to_track_quat('Z', 'Y').to_matrix().to_4x4() @ roll
            best = np.array(Matrix.Translation(s['at']) @ rot)
            best[2, 3] = 1.6
            while True:
                m = best.copy()
                m[2, 3] -= .006
                if gap(*beads(s, m), placed) < .006:
                    break
                best = m
        placed.append(beads(s, best))
        out.append((s, best))
    return out


wood = []
for s, start in stack():
    P, _, _ = shell(s, 18, 14)
    n, m = P.shape[:2]
    v = P.reshape(-1, 3)
    f = [(i * m + k, i * m + (k + 1) % m, (i + 1) * m + (k + 1) % m, (i + 1) * m + k) for i in range(n - 1) for k in range(m)]
    f += [tuple(range(m))[::-1], tuple(range((n - 1) * m, n * m))]
    me = bpy.data.meshes.new('w')
    me.from_pydata(v.tolist(), [], f)
    o = bpy.data.objects.new(f"wood{s['id']:02d}", me)
    sc.collection.objects.link(o)
    o.matrix_world = Matrix(start.tolist())
    bpy.context.view_layer.objects.active = o
    o.select_set(True)
    bpy.ops.rigidbody.object_add(type='ACTIVE')
    o.select_set(False)
    b = o.rigid_body
    b.collision_shape = 'CONVEX_HULL'
    b.mass = 500 * np.pi * s['r0'] * s['r1'] * s['length']
    b.friction, b.restitution, b.linear_damping, b.angular_damping = 1.0, 0.0, .6, .8
    b.use_margin, b.collision_margin = True, .001
    wood.append((s, o, start))
# Feet of leaning pieces are dug into the sand: a small hidden stop sits behind each one.
for s, o, start in wood:
    if abs(s['aim'][2]) <= .35:
        continue
    c, r = beads(s, start)
    k = int(np.argmin(c[:, 2]))
    out_ = np.array([c[k, 0], c[k, 1], 0]) / np.hypot(c[k, 0], c[k, 1])
    for turn in (-.8, 0, .8):
        d = np.array([out_[0] * np.cos(turn) - out_[1] * np.sin(turn), out_[0] * np.sin(turn) + out_[1] * np.cos(turn), 0])
        bpy.ops.mesh.primitive_cube_add(size=1, location=(c[k] * [1, 1, 0] + d * (r[k] + .05)).tolist() , rotation=(0, 0, float(np.arctan2(d[1], d[0]))), scale=(.06, .10, .12))
        bpy.ops.rigidbody.object_add(type='PASSIVE')
        bpy.context.object.rigid_body.friction = 1.0
last = None
for f in range(1, 261):
    sc.frame_set(f)
    if f in (200, 260):
        dg = bpy.context.evaluated_depsgraph_get()
        now = [np.array(o.evaluated_get(dg).matrix_world) for _, o, _ in wood]
        if last is not None:
            print('still moving by', max(np.abs(a - b).max() for a, b in zip(now, last)))
        last = now
out = []
moved = [np.linalg.norm(m[:3, 3] - a[:3, 3]) for (_, _, a), m in zip(wood, last)]
print('settled by (m)', np.round(sorted(moved)[-6:], 3))
for (s, _, start), m in zip(wood, last):
    out.append({**s, 'matrix': m.tolist()})
    P, _, _ = shell(s, 18, 14)
    w = P.reshape(-1, 3) @ m[:3, :3].T + m[:3, 3]
    out[-1]['low'], out[-1]['high'], out[-1]['reach'] = float(w[:, 2].min()), float(w[:, 2].max()), float(np.hypot(w[:, 0], w[:, 1]).max())
json.dump(out, open(root / 'maps' / 'pile.json', 'w'))
print('pieces', len(out), 'pile height', max(o['high'] for o in out), 'reach', max(o['reach'] for o in out), 'lowest', min(o['low'] for o in out))
