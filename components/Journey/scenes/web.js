import { galToScene, gauss, lerp, pointsMaterial, rng, smoothstep, spriteTexture, strided, track } from "../util";

// Large-scale structure. Units: 1 Mpc = 1. Local Group at the origin, Virgo
// and the Laniakea filaments around it, then the whole observable universe as
// a fine-grained ball with the last-scattering glow at its edge.
export const createWeb = async (THREE, { small }) => {
  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(42, 1, 0.1, 200000);
  const sprite = spriteTexture(THREE, { core: 0.6 });
  const r = rng(77);

  // Nodes (clusters) within 300 Mpc; Virgo and the Great Attractor fixed.
  const nodes = [];
  const virgo = galToScene(283.8, 74.4).map((v) => v * 16.5);
  const ga = galToScene(307, 9).map((v) => v * 70);
  nodes.push([0, 0, 0], virgo, ga);
  for (let i = 0; i < 420; i++) {
    const d = 12 + Math.pow(r(), 0.75) * 300;
    const th = r() * Math.PI * 2;
    const ph = Math.acos(2 * r() - 1);
    nodes.push([Math.sin(ph) * Math.cos(th) * d, Math.cos(ph) * d, Math.sin(ph) * Math.sin(th) * d]);
  }
  // Filaments: each node links to its three nearest neighbours.
  // Each node links to its nearest neighbours; every filament bows a little
  // so the web looks woven rather than drawn with a ruler.
  const links = [];
  nodes.forEach((a, i) => {
    const ds = nodes.map((b, j) => [Math.hypot(a[0] - b[0], a[1] - b[1], a[2] - b[2]), j]).filter((x) => x[1] !== i).sort((x, y) => x[0] - y[0]);
    const k = 2 + Math.floor(r() * 3);
    for (let q = 0; q < k; q++) if (ds[q] && ds[q][1] > i && ds[q][0] < 70) links.push([i, ds[q][1], ds[q][0]]);
  });
  const total = small ? 90000 : 260000;
  const pos = new Float32Array(total * 3);
  const col = new Float32Array(total * 3);
  const size = new Float32Array(total);
  const phase = new Float32Array(total);
  let n = 0;
  const put = (x, y, z, b, s, tint = [1, 0.95, 0.85]) => {
    if (n >= total) return;
    pos.set([x, y, z], n * 3);
    col.set([tint[0] * b, tint[1] * b, tint[2] * b], n * 3);
    size[n] = s;
    phase[n] = r() * 6.28;
    n++;
  };
  const totalLen = links.reduce((a, l) => a + l[2], 0);
  const filamentBudget = Math.floor(total * 0.6);
  links.forEach(([i, j, len]) => {
    const a = nodes[i];
    const b = nodes[j];
    const cnt = Math.max(16, Math.floor((len / totalLen) * filamentBudget));
    const bow = [gauss(r) * len * 0.12, gauss(r) * len * 0.12, gauss(r) * len * 0.12];
    const thick = 0.6 + r() * 1.2;
    for (let k = 0; k < cnt; k++) {
      const u = r();
      const s4 = 4 * u * (1 - u);
      // Denser towards the ends (clusters), thinner in the middle.
      // Thin threads: a tight core with a little scatter, slightly looser mid-span.
      const spread = (0.45 + 0.9 * Math.sin(u * Math.PI)) * thick * (r() < 0.8 ? 1 : 2.6);
      put(
        lerp(a[0], b[0], u) + bow[0] * s4 + gauss(r) * spread,
        lerp(a[1], b[1], u) + bow[1] * s4 + gauss(r) * spread,
        lerp(a[2], b[2], u) + bow[2] * s4 + gauss(r) * spread,
        0.3 + 0.5 * r(),
        0.5 + r() * 1.1,
        [0.42, 0.68, 1.0]
      );
    }
  });
  const clusterBudget = Math.floor(total * 0.32 / nodes.length);
  nodes.forEach((a, i) => {
    const big = i < 3;
    const cnt = big ? clusterBudget * 12 : clusterBudget;
    const sg = big ? 2.6 : 0.7 + r() * 1.2;
    for (let k = 0; k < cnt; k++) {
      put(a[0] + gauss(r) * sg, a[1] + gauss(r) * sg, a[2] + gauss(r) * sg, 0.35 + 0.45 * r(), 0.4 + r() * 0.9, big ? [1, 0.72, 0.4] : [1, 0.8, 0.52]);
    }
  });
  while (n < total) {
    const d = Math.pow(r(), 0.5) * 320;
    const th = r() * Math.PI * 2;
    const ph = Math.acos(2 * r() - 1);
    put(Math.sin(ph) * Math.cos(th) * d, Math.cos(ph) * d, Math.sin(ph) * Math.sin(th) * d, 0.15 + 0.2 * r(), 0.5);
  }
  const geo = new THREE.BufferGeometry();
  geo.setAttribute("position", new THREE.BufferAttribute(pos, 3));
  geo.setAttribute("color", new THREE.BufferAttribute(col, 3));
  geo.setAttribute("size", new THREE.BufferAttribute(size, 1));
  geo.setAttribute("phase", new THREE.BufferAttribute(phase, 1));
  const webMat = pointsMaterial(THREE, { map: sprite, intensity: 1.7, minPx: 1, maxPx: 4 });
  const web = new THREE.Points(geo, webMat);
  // Pulled far back, the whole web lands on a few hundred pixels and every
  // point blends into the same ones, so a quarter of them (at four times the
  // brightness) reads the same. With all of them it ran at ~10 fps on an M4.
  const FAR_STRIDE = 4;
  const geoFar = FAR_STRIDE > 1 ? strided(THREE, geo, FAR_STRIDE) : geo;
  web.frustumCulled = false;
  scene.add(web);
  // Soft haze over the same structure so the filaments read as gas, not dots.
  const HAZE_STRIDE = small ? 6 : 2;
  const HAZE_I = 0.17;
  const hazeMat = pointsMaterial(THREE, { map: spriteTexture(THREE, { core: 0.0, falloff: 1.4 }), intensity: HAZE_I * HAZE_STRIDE, minPx: 4, maxPx: 34 });
  const hazeGeo = HAZE_STRIDE > 1 ? strided(THREE, geo, HAZE_STRIDE) : geo;
  // Far back the haze piles onto the same few pixels too (and is nearly
  // faded out): 1 in 16 carries it there.
  const HAZE_FAR = 16;
  const hazeGeoFar = strided(THREE, geo, HAZE_FAR);
  const haze = new THREE.Points(hazeGeo, hazeMat);
  haze.frustumCulled = false;
  scene.add(haze);

  // The Local Group itself for the hand-off: Milky Way and Andromeda glows.
  const lgMat = new THREE.SpriteMaterial({ map: sprite, color: 0xfff0d8, transparent: true, depthWrite: false, blending: THREE.AdditiveBlending });
  const mwS = new THREE.Sprite(lgMat);
  mwS.scale.setScalar(0.12);
  const m31d = galToScene(121.17, -21.57);
  const m31S = new THREE.Sprite(lgMat);
  m31S.position.set(m31d[0] * 0.78, m31d[1] * 0.78, m31d[2] * 0.78);
  m31S.scale.setScalar(0.16);
  scene.add(mwS, m31S);

  // The observable universe: a uniform ball of faint points, radius 14,000 Mpc.
  const un = small ? 60000 : 140000;
  const upos = new Float32Array(un * 3);
  const ucol = new Float32Array(un * 3);
  const usize = new Float32Array(un);
  const uphase = new Float32Array(un);
  const R = 14000;
  // Not a uniform fog: galaxies sit on the walls and threads of a foam, with
  // voids between. Two scales of interfering plane waves give that pattern
  // cheaply; a point survives where the field is near zero (a wall).
  const waves = [];
  for (let k = 0; k < 6; k++) {
    const th = r() * Math.PI * 2;
    const ph = Math.acos(2 * r() - 1);
    const f = ((k < 3 ? 1 : 2.4) * Math.PI * 2) / 2600;
    waves.push([Math.sin(ph) * Math.cos(th) * f, Math.cos(ph) * f, Math.sin(ph) * Math.sin(th) * f, r() * 6.28]);
  }
  const foam = (x, y, z) => {
    let a = 0;
    let b = 0;
    for (let k = 0; k < 3; k++) a += Math.sin(waves[k][0] * x + waves[k][1] * y + waves[k][2] * z + waves[k][3]);
    for (let k = 3; k < 6; k++) b += Math.sin(waves[k][0] * x + waves[k][1] * y + waves[k][2] * z + waves[k][3]);
    return Math.exp(-a * a * 5.0) * 0.8 + Math.exp(-b * b * 6.0) * 0.4;
  };
  for (let i = 0; i < un; i++) {
    let x, y, z, d;
    for (let tries = 0; tries < 24; tries++) {
      d = Math.cbrt(r()) * R;
      const th = r() * Math.PI * 2;
      const ph = Math.acos(2 * r() - 1);
      x = Math.sin(ph) * Math.cos(th) * d;
      y = Math.cos(ph) * d;
      z = Math.sin(ph) * Math.sin(th) * d;
      if (r() < foam(x, y, z) + 0.015) break;
    }
    upos.set([x, y, z], i * 3);
    const b = 0.5 + 0.6 * r();
    const warm = d / R;
    ucol.set([b, b * (0.95 - 0.1 * warm), b * (0.9 - 0.25 * warm)], i * 3);
    usize[i] = 200 + r() * 520;
    uphase[i] = r() * 6.28;
  }
  const ugeo = new THREE.BufferGeometry();
  ugeo.setAttribute("position", new THREE.BufferAttribute(upos, 3));
  ugeo.setAttribute("color", new THREE.BufferAttribute(ucol, 3));
  ugeo.setAttribute("size", new THREE.BufferAttribute(usize, 1));
  ugeo.setAttribute("phase", new THREE.BufferAttribute(uphase, 1));
  const uniMat = pointsMaterial(THREE, { map: spriteTexture(THREE, { core: 0.15, falloff: 1.5 }), intensity: 2.0, minPx: 1.0, maxPx: 4 });
  const universe = new THREE.Points(ugeo, uniMat);
  universe.frustumCulled = false;
  scene.add(universe);
  // Last-scattering surface: a faint warm shell at the edge.
  const cmb = new THREE.Mesh(
    new THREE.SphereGeometry(R * 1.02, 64, 48),
    new THREE.ShaderMaterial({
      transparent: true,
      depthWrite: false,
      blending: THREE.AdditiveBlending,
      side: THREE.FrontSide,
      uniforms: { fade: { value: 0 } },
      vertexShader: `varying vec3 vN; varying vec3 vW; void main(){ vN = normalize(mat3(modelMatrix) * normal); vec4 w = modelMatrix * vec4(position, 1.0); vW = w.xyz; gl_Position = projectionMatrix * viewMatrix * w; }`,
      fragmentShader: `
        precision highp float; uniform float fade; varying vec3 vN; varying vec3 vW;
        float hash(vec3 p){ return fract(sin(dot(p, vec3(127.1, 311.7, 74.7))) * 43758.5453); }
        float noise(vec3 p){ vec3 i = floor(p); vec3 f = fract(p); f = f*f*(3.0-2.0*f);
          return mix(mix(mix(hash(i), hash(i+vec3(1,0,0)), f.x), mix(hash(i+vec3(0,1,0)), hash(i+vec3(1,1,0)), f.x), f.y),
                     mix(mix(hash(i+vec3(0,0,1)), hash(i+vec3(1,0,1)), f.x), mix(hash(i+vec3(0,1,1)), hash(i+vec3(1,1,1)), f.x), f.y), f.z); }
        void main(){
          vec3 V = normalize(cameraPosition - vW);
          float a = max(dot(normalize(vN), V), 0.0);
          // The afterglow's real look: tiny warm and cool patches, thickest
          // where we see through most of the shell.
          vec3 q = normalize(vN);
          float n = noise(q * 24.0) * 0.45 + noise(q * 53.0 + 5.0) * 0.55;
          vec3 col = mix(vec3(0.5, 0.46, 0.62), vec3(1.0, 0.56, 0.24), smoothstep(0.25, 0.65, n)) * (0.55 + 0.9 * n);
          float rim = pow(1.0 - a, 2.0) * 0.8 + 0.05;
          gl_FragColor = vec4(col * rim * fade, rim * fade);
        }`,
    })
  );
  scene.add(cmb);

  const dir = new THREE.Vector3(0.5, 0.62, 0.6).normalize();
  const Y = new THREE.Vector3(0, 1, 0);
  const resize = (w, h) => {
    camera.aspect = w / h;
    camera.updateProjectionMatrix();
  };
  const update = ({ t, time }) => {
    webMat.uniforms.time.value = time;
    uniMat.uniforms.time.value = time;
    const d = track([[0, 4.2], [0.3, 120], [0.6, 640], [0.82, 20000], [1, 46000]], t, { log: true });
    const spin = t * 0.9;
    camera.position.copy(dir).applyAxisAngle(Y, spin).multiplyScalar(d);
    camera.lookAt(0, 0, 0);
    camera.near = d * 0.002;
    camera.far = d * 40 + 40000;
    camera.updateProjectionMatrix();
    webMat.uniforms.scale.value = 900;
    webMat.uniforms.fade.value = 1 - smoothstep(0.62, 0.85, t);
    hazeMat.uniforms.scale.value = 2600;
    hazeMat.uniforms.time.value = time;
    hazeMat.uniforms.fade.value = (1 - smoothstep(0.55, 0.8, t)) * smoothstep(0.08, 0.3, t);
    uniMat.uniforms.scale.value = 700;
    uniMat.uniforms.fade.value = smoothstep(0.42, 0.64, t);
    cmb.material.uniforms.fade.value = smoothstep(0.7, 0.95, t);
    // Skip layers that are fully faded out.
    web.visible = webMat.uniforms.fade.value > 0;
    const far = t > 0.68;
    web.geometry = far ? geoFar : geo;
    webMat.uniforms.intensity.value = far ? 1.7 * FAR_STRIDE : 1.7;
    // Below ~1 % it no longer shows; it was still costing ~60 ms a frame.
    haze.visible = hazeMat.uniforms.fade.value > 0.01;
    haze.geometry = far ? hazeGeoFar : hazeGeo;
    hazeMat.uniforms.intensity.value = HAZE_I * (far ? HAZE_FAR : HAZE_STRIDE);
    universe.visible = uniMat.uniforms.fade.value > 0;
    cmb.visible = cmb.material.uniforms.fade.value > 0;
    lgMat.opacity = 1 - smoothstep(0.1, 0.3, t);
  };
  return { scene, camera, update, resize, ready: Promise.resolve(), dispose: () => {} };
};
