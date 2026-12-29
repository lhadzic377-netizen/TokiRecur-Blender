// Compress the Blender export: WebP textures, meshopt geometry, a lighter copy for phones.
import { NodeIO } from '@gltf-transform/core';
import { ALL_EXTENSIONS } from '@gltf-transform/extensions';
import { dedup, prune, meshopt } from '@gltf-transform/functions';
import { MeshoptEncoder, MeshoptDecoder } from 'meshoptimizer';
import sharp from 'sharp';
import { statSync } from 'node:fs';

await MeshoptEncoder.ready;
await MeshoptDecoder.ready;
const src = '../blender/cache/horse_raw.glb';
for (const [out, head, body, nq] of [['public/model/horse.glb', 4096, 2048, 86], ['public/model/horse-phone.glb', 2048, 1024, 84]]) {
  const io = new NodeIO().registerExtensions(ALL_EXTENSIONS)
    .registerDependencies({ 'meshopt.encoder': MeshoptEncoder, 'meshopt.decoder': MeshoptDecoder });
  const doc = await io.read(src);
  // the skin gets its colour from textures; the sculpt's vertex colours would multiply on top
  for (const m of doc.getRoot().listMeshes()) if (m.getName() === 'Horse_Web')
    for (const p of m.listPrimitives()) for (const a of ['COLOR_0', 'COLOR_1']) p.setAttribute(a, null);
  await doc.transform(dedup(), prune({ keepAttributes: true }));
  for (const t of doc.getRoot().listTextures()) {
    const n = t.getName() + t.getURI();
    const max = n.includes('body') ? body : n.includes('eye') ? 512 : n.includes('_orm') ? head / 2 : head;
    const normal = n.includes('normal');
    const buf = await sharp(t.getImage()).resize(max, max, { fit: 'inside', withoutEnlargement: true })
      .webp({ quality: normal ? nq : 84, smartSubsample: true, effort: 5 }).toBuffer();
    t.setImage(buf).setMimeType('image/webp');
    console.log(' ', n, max, (buf.length / 1e6).toFixed(2), 'MB');
  }
  const { EXTTextureWebP } = await import('@gltf-transform/extensions');
  doc.createExtension(EXTTextureWebP).setRequired(true);
  await doc.transform(meshopt({ encoder: MeshoptEncoder, level: 'medium', quantizePosition: 16, quantizeNormal: 12, quantizeTexcoord: 14 }));
  await io.write(out, doc);
  console.log(out, (statSync(out).size / 1e6).toFixed(2), 'MB');
}
