// Unpack and repack public/models/om.glb around scripts/om-likeness.py.
// The tools are not site dependencies; run it from a scratch folder:
//   pnpm add @gltf-transform/core @gltf-transform/extensions @gltf-transform/functions meshoptimizer sharp
//   node avatar.mjs unpack om.glb plain.glb
//   blender -b -P om-likeness.py -- plain.glb shaped.glb
//   node avatar.mjs pack shaped.glb om.glb
import { NodeIO } from "@gltf-transform/core";
import { ALL_EXTENSIONS } from "@gltf-transform/extensions";
import { dedup, dequantize, meshopt, prune, resample } from "@gltf-transform/functions";
import { MeshoptDecoder, MeshoptEncoder } from "meshoptimizer";
import sharp from "sharp";

const [mode, src, dst] = process.argv.slice(2);
await MeshoptDecoder.ready;
await MeshoptEncoder.ready;
const io = new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies({ "meshopt.decoder": MeshoptDecoder, "meshopt.encoder": MeshoptEncoder });
const doc = await io.read(src);
const root = doc.getRoot();

if (mode === "unpack") {
  await doc.transform(dequantize());
  for (const t of root.listTextures()) t.setImage(new Uint8Array(await sharp(t.getImage()).png().toBuffer())).setMimeType("image/png");
  for (const e of root.listExtensionsUsed()) if (/meshopt|webp|quant/.test(e.extensionName)) e.dispose();
} else {
  await doc.transform(resample(), prune(), dedup());
  // Longest side and WebP quality per map; the face is seen closest.
  const rules = [
    [/lash|opacity.*body|body.*opacity/i, 512, 70],
    [/body.*normal/i, 1024, 72],
    [/normal/i, 512, 72],
    [/body/i, 2048, 76],
    [/hair/i, 1024, 58],
    [/shoes/i, 512, 72],
    [/./, 1024, 74],
  ];
  for (const t of root.listTextures()) {
    const name = `${t.getName()} ${t.getURI()}`;
    const [, size, quality] = rules.find(([re]) => re.test(name));
    const img = await sharp(t.getImage()).resize(size, size, { fit: "inside", withoutEnlargement: true }).webp({ quality, alphaQuality: 75, effort: 6 }).toBuffer();
    t.setImage(new Uint8Array(img)).setMimeType("image/webp");
    console.log(name.trim(), size, `${(img.length / 1024).toFixed(0)} KB`);
  }
  doc.createExtension(ALL_EXTENSIONS.find((e) => e.EXTENSION_NAME === "EXT_texture_webp")).setRequired(true);
  await doc.transform(meshopt({ encoder: MeshoptEncoder, level: "medium" }));
}
await io.write(dst, doc);
