"""Simulates the storm sparks in a GPU compute shader and caches them to sparks.npz.

Each particle is integrated from its birth on a looping timeline, so frame 240
flows back into frame 1.
"""
import math
import os
import random
import sys

import gpu
import numpy as np
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build  # noqa: E402

COUNT = 4096
EMITTERS = 1024
OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "sparks.npz")

SOURCE = """
float hash(uint n) {
  n = (n ^ 61u) ^ (n >> 16u);
  n *= 9u;
  n = n ^ (n >> 4u);
  n *= 0x27d4eb2du;
  n = n ^ (n >> 15u);
  return float(n & 0x00ffffffu) / 16777216.0;
}

vec3 swirl(vec3 p) {
  return vec3(sin(p.y * 9.0 + 1.3) - cos(p.z * 7.0),
              sin(p.z * 8.0 + 4.1) - cos(p.x * 9.0 + 2.0),
              sin(p.x * 7.0 + 0.7) - cos(p.y * 8.0 + 5.2));
}

void main() {
  uint i = gl_GlobalInvocationID.x;
  int frame = int(gl_GlobalInvocationID.y);
  ivec2 texel = ivec2(int(i), frame);

  int birth = int(hash(i * 7u + 1u) * float(frames));
  int age = (frame - birth + frames) % frames;
  int life = 12 + int(pow(hash(i * 7u + 2u), 1.6) * 44.0);
  if (age >= life) {
    imageStore(pos_img, texel, vec4(0.0, 0.0, 0.0, -1.0));
    imageStore(vel_img, texel, vec4(0.0));
    return;
  }

  int e = int(hash(i * 7u + 3u) * float(emitter_count));
  vec3 start = texelFetch(emitters, ivec2(e, 0), 0).xyz;
  float angle = 6.2831853 * float(birth) / float(frames);
  float c = cos(angle), s = sin(angle);
  vec3 p = vec3(c * start.x - s * start.y, s * start.x + c * start.y, start.z);

  vec3 random_dir = normalize(vec3(hash(i * 7u + 4u), hash(i * 7u + 5u), hash(i * 7u + 6u)) - 0.5);
  vec3 outward = normalize(p - centre);
  vec3 v = normalize(outward + random_dir * 1.1) * (0.18 + 1.25 * pow(hash(i * 11u + 9u), 2.0));

  const float dt = 1.0 / 30.0;
  for (int k = 0; k < age; k++) {
    vec3 accel = swirl(p) * 0.55 + vec3(0.0, 0.0, -0.75) - v * 1.7;
    v += accel * dt;
    p += v * dt;
    if (p.z < 0.004) {
      p.z = 0.004;
      v.z = abs(v.z) * 0.45;
    }
  }
  float fade = 1.0 - float(age) / float(life);
  float size = (0.45 + 0.9 * hash(i * 13u + 3u)) * sqrt(fade);
  imageStore(pos_img, texel, vec4(p, size));
  imageStore(vel_img, texel, vec4(v, 0.0));
}
"""


def emitter_points():
    """Points on the head surface in the un-spun world space of the weapon."""
    head_height = build.HOVER - build.HANDLE_BOTTOM
    pivot = Vector((0, 0, -0.45))
    rot = Matrix.Rotation(build.TILT, 3, "Y")
    location = Vector((0, 0, head_height + pivot.z)) - rot @ pivot
    surface = build.head_surface_points()
    edge = []
    for k in range(120):
        p = build.blade_point(k / 119, 1.0)
        edge.append(Vector((p.x, 0, p.y)))
    rng = random.Random(21)
    pool = surface + edge * 3
    points = [location + rot @ rng.choice(pool) for _ in range(EMITTERS)]
    return points, location


def simulate():
    points, centre = emitter_points()
    flat = [c for p in points for c in (p.x, p.y, p.z, 1.0)]
    emitters = gpu.types.GPUTexture((EMITTERS, 1), format="RGBA32F",
                                    data=gpu.types.Buffer("FLOAT", len(flat), flat))
    positions = gpu.types.GPUTexture((COUNT, build.FRAMES), format="RGBA32F")
    velocities = gpu.types.GPUTexture((COUNT, build.FRAMES), format="RGBA32F")

    info = gpu.types.GPUShaderCreateInfo()
    info.image(0, "RGBA32F", "FLOAT_2D", "pos_img", qualifiers={"WRITE"})
    info.image(1, "RGBA32F", "FLOAT_2D", "vel_img", qualifiers={"WRITE"})
    info.sampler(0, "FLOAT_2D", "emitters")
    info.push_constant("INT", "emitter_count")
    info.push_constant("INT", "frames")
    info.push_constant("VEC3", "centre")
    info.local_group_size(64, 1)
    info.compute_source(SOURCE)
    shader = gpu.shader.create_from_info(info)

    shader.bind()
    shader.image("pos_img", positions)
    shader.image("vel_img", velocities)
    shader.uniform_sampler("emitters", emitters)
    shader.uniform_int("emitter_count", EMITTERS)
    shader.uniform_int("frames", build.FRAMES)
    shader.uniform_float("centre", centre)
    gpu.compute.dispatch(shader, COUNT // 64, build.FRAMES, 1)

    pos = np.array(positions.read().to_list(), dtype=np.float32).reshape(build.FRAMES, COUNT, 4)
    vel = np.array(velocities.read().to_list(), dtype=np.float32).reshape(build.FRAMES, COUNT, 4)
    alive = pos[:, :, 3] > 0
    frame = np.broadcast_to(np.arange(build.FRAMES)[:, None], alive.shape)[alive]
    np.savez_compressed(OUT, position=pos[alive][:, :3], size=pos[alive][:, 3],
                        velocity=vel[alive][:, :3], frame=frame.astype(np.int32))
    per_frame = alive.sum(axis=1)
    print("SPARKS", gpu.platform.renderer_get(), int(alive.sum()), "points,",
          int(per_frame.min()), "to", int(per_frame.max()), "per frame", flush=True)


try:
    gpu.init()
except (AttributeError, SystemError) as exc:
    print("gpu.init:", exc)
simulate()
