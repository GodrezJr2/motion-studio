// Live 3D in a scene: three.js + the asset library (assets3d/), driven by the GSAP timeline. Seek-safe: nothing
// animates on its own; the world draws once per timeline update and on every MS.seek (studio scrub, lint, render).
//
//   <script type="importmap">{"imports":{"three":"/vendor/three/build/three.module.js","three/addons/":"/vendor/three/examples/jsm/"}}</script>
//   <script type="module" src="/core/three.mjs"></script>      after runtime.js; sets MS.three
//   <script type="module" src="scene.js"></script>
//
//   const w = await MS.three("#gl", { exposure: 1, bloom: 0.6, fog: 0.035, env: "dusk" });
//   const cam = await w.asset("tokyo-street/film-camera", { at: [0.8, 3, 0.72], rot: -30 });
//   await w.street(await (await fetch("street.json")).json());        // same layout JSON as blender/kit_scene.py
//   tl.to(w.cam, { x: 0, y: 2, z: 1.2, tx: 0.8, ty: 3, tz: 0.75, lens: 50, duration: 3, ease: "ms.out" });
//   w.attach(tl); MS.register(tl, {...});
//
// Coordinates are Blender's (metres, Z up, -Y = an asset's front) everywhere in this API, so a layout or a pose
// copied from Blender works unchanged: w.v(x, y, z) is the three.js vector.
import * as THREE from "three";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";
import { DRACOLoader } from "three/addons/loaders/DRACOLoader.js";
import { RGBELoader } from "three/addons/loaders/RGBELoader.js";
import { EffectComposer } from "three/addons/postprocessing/EffectComposer.js";
import { RenderPass } from "three/addons/postprocessing/RenderPass.js";
import { UnrealBloomPass } from "three/addons/postprocessing/UnrealBloomPass.js";
import { OutputPass } from "three/addons/postprocessing/OutputPass.js";
import { BokehPass } from "three/addons/postprocessing/BokehPass.js";
import { SMAAPass } from "three/addons/postprocessing/SMAAPass.js";
import { RoomEnvironment } from "three/addons/environments/RoomEnvironment.js";

const LIB = "/assets3d/";
const ENVS = { dusk: LIB + "_src/polyhaven/modern_evening_street_2k.hdr" };
const draco = new DRACOLoader().setDecoderPath("/vendor/three/examples/jsm/libs/draco/gltf/");
const loader = new GLTFLoader().setDRACOLoader(draco);
const cache = new Map();
const load = id => {
  if (!cache.has(id)) cache.set(id, loader.loadAsync(`${LIB}${id}/${id.split("/").pop()}.glb`));
  return cache.get(id);
};
const metaCache = new Map();
export const meta = id => {
  if (!metaCache.has(id)) metaCache.set(id, fetch(`${LIB}${id}/meta.json`).then(r => r.json()));
  return metaCache.get(id);
};
const v = (x = 0, y = 0, z = 0) => new THREE.Vector3(x, z, -y);   // Blender (Z up) -> three (Y up)

export async function three(canvas, o = {}) {
  canvas = typeof canvas === "string" ? document.querySelector(canvas) : canvas;
  const W = o.width || canvas.clientWidth || 1080, H = o.height || canvas.clientHeight || 1920;
  const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, preserveDrawingBuffer: true, powerPreference: "high-performance" });
  renderer.setPixelRatio(o.pixelRatio || 1); renderer.setSize(W, H, false);
  // AgX for night/cinematic scenes; "neutral" (Khronos PBR Neutral) keeps white and brand colours true for
  // product shots on a light ground
  renderer.toneMapping = o.toneMapping === "neutral" ? THREE.NeutralToneMapping : THREE.AgXToneMapping; renderer.toneMappingExposure = o.exposure ?? 1;
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  if (o.shadows !== false) { renderer.shadowMap.enabled = true; renderer.shadowMap.type = THREE.PCFSoftShadowMap; }
  const scene = new THREE.Scene();
  scene.background = new THREE.Color(o.background || "#0b0f1a");
  if (o.fog) scene.fog = new THREE.FogExp2(o.fogColor || scene.background, o.fog);
  if (o.env === "studio") {
    // product-shot light: three's RoomEnvironment (softbox room), no download. Bright, neutral reflections on
    // glass, aluminium and plastic.
    const pm = new THREE.PMREMGenerator(renderer);
    scene.environment = pm.fromScene(new RoomEnvironment(), 0.04).texture; pm.dispose();
    scene.environmentIntensity = o.envIntensity ?? 1;
  } else if (o.env !== false) {
    const tex = await new RGBELoader().loadAsync(ENVS[o.env || "dusk"] || o.env);
    tex.mapping = THREE.EquirectangularReflectionMapping;
    const pm = new THREE.PMREMGenerator(renderer);
    scene.environment = pm.fromEquirectangular(tex).texture; tex.dispose(); pm.dispose();
    scene.environmentIntensity = o.envIntensity ?? 0.35;
  }
  if (o.sky) scene.background = skyTexture(o.sky);
  const camera = new THREE.PerspectiveCamera(40, W / H, 0.03, 400);
  // the tweenable camera: position x/y/z, target tx/ty/tz (Blender coords), lens in mm (36 mm sensor, AUTO fit like
  // Blender), roll in degrees
  // Natural camera (Jay, 2 Dec 2026: "kamera jangan kaku"): drift = slow breathing of the operator in metres
  // (0.003-0.006 for a product shot); shake = 1.3-3.1 Hz hand tremor, which reads as "shaky" on sharp phones and UI
  // (Jay, same day): keep it 0 for product ads, use it only for a documentary feel. Both are a pure function of the
  // timeline time (seeded sum of sines), so scrub, lint and render agree. focus = metres to the focal plane (0 = the
  // target distance), aperture = blur strength for DOF (o.dof on), 0 keeps everything sharp.
  const cam = { x: 0, y: -8, z: 1.6, tx: 0, ty: 0, tz: 1.4, lens: 35, roll: 0, shake: 0, drift: 0, focus: 0, aperture: 0, ...(o.cam || {}) };
  const hh = handheld(o.seed || 7);
  const composer = new EffectComposer(renderer);
  composer.setPixelRatio(o.pixelRatio || 1); composer.setSize(W, H);
  composer.addPass(new RenderPass(scene, camera));
  let bloom = null;
  if (o.bloom) { bloom = new UnrealBloomPass(new THREE.Vector2(W, H), o.bloom, o.bloomRadius ?? 0.55, o.bloomThreshold ?? 0.9); composer.addPass(bloom); }
  let bokeh = null;
  if (o.dof) { bokeh = new BokehPass(scene, camera, { focus: 1, aperture: 0, maxblur: o.maxblur ?? 0.012 }); composer.addPass(bokeh); }
  composer.addPass(new OutputPass());
  if (o.smaa !== false && o.dof) composer.addPass(new SMAAPass(W, H));   // the composer's targets drop MSAA

  const world = {
    THREE, scene, camera, renderer, composer, bloom, cam, v, t: 0,
    lightScale: o.lights ?? 1,
    /** Place one library asset (kit/name). opts: at [x,y,z], rot (deg about up), scale, lights (x intensity), shadows */
    async asset(id, p = {}) {
      const g = await load(id.includes("/") ? id : `${o.kit || "tokyo-street"}/${id}`);
      const obj = g.scene.clone(true);
      obj.name = id;
      place(obj, p);
      const ls = (p.lights ?? 1) * world.lightScale, drop = [];
      obj.traverse(n => {
        if (n.isMesh) { n.castShadow = p.shadows !== false; n.receiveShadow = true;
          if (p.tint) n.material = Array.isArray(n.material) ? n.material.map(m => tinted(m, p.tint)) : tinted(n.material, p.tint);
          const ms = Array.isArray(n.material) ? n.material : [n.material];
          for (const m of ms) if (m.transparent) { m.depthWrite = false; n.castShadow = false; } }
        // every light costs every fragment in three's forward renderer: lights: 0 removes them
        if (n.isLight) { if (ls <= 0) drop.push(n); else { n.intensity *= ls; n.castShadow = false; if (n.isPointLight) n.decay = 2; } }
      });
      for (const n of drop) n.parent.remove(n);
      (p.parent || scene).add(obj);
      return obj;
    },
    /** A street from a layout JSON (the format blender/kit_scene.py reads). Returns the placed objects. */
    async street(L) {
      const X = frame(L), placements = expand(L).map(X.place), kit = L.kit || o.kit || "tokyo-street";
      const objs = await Promise.all(placements.map(pl => world.asset(kit + "/" + pl.asset, { lights: L.lights, ...pl })));
      for (const [a, b] of wires(L)) world.wire(X.pt(a), X.pt(b), L.wireSag ?? 0.45);
      for (const m of masses(L)) world.mass(X, m);
      return objs;
    },
    /** A city: several streets (each with origin [x, y] and rot in degrees), extra items and a base ground plane. */
    async city(C) {
      if (C.base) world.base(C.base);
      const all = await Promise.all((C.streets || []).map(s => world.street({ kit: C.kit, ...s })));
      const extra = await Promise.all((C.items || []).map(it => world.asset(C.kit + "/" + it.asset, it)));
      return [...all.flat(), ...extra];
    },
    /** A building body (street-local box: x across, y along, from masses()) with a scatter of lit windows. */
    mass(X, m) {
      const g = new THREE.BoxGeometry(m.w, m.h, m.d);
      boxUV(g, m.w, m.h, m.d);
      const mesh = new THREE.Mesh(g, massMat(m.seed));
      mesh.position.copy(v(...X.pt([m.x, m.y, m.h / 2]))); mesh.rotation.y = X.rot * Math.PI / 180;
      mesh.castShadow = mesh.receiveShadow = true; scene.add(mesh); return mesh;
    },
    /** A dark ground plane under the whole city (lots, gaps between blocks) */
    base(b) {
      const m = new THREE.Mesh(new THREE.PlaneGeometry(b.size || 300, b.size || 300),
        new THREE.MeshStandardMaterial({ color: b.color || "#16181c", roughness: 0.55, metalness: 0 }));
      m.rotation.x = -Math.PI / 2; m.position.y = -0.012; m.receiveShadow = true; scene.add(m); return m;
    },
    /** A sagging cable between two Blender-space points */
    wire(a, b, sag = 0.4, r = 0.009) {
      const pts = []; for (let i = 0; i <= 24; i++) { const t = i / 24; pts.push(v(a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t - sag * 4 * t * (1 - t))); }
      const m = new THREE.Mesh(new THREE.TubeGeometry(new THREE.CatmullRomCurve3(pts), 48, r, 5), wireMat);
      scene.add(m); return m;
    },
    /** A camera path through Blender-space points, sampled by arc length (even speed): path.at(u) -> [x,y,z] */
    path(points) {
      const c = new THREE.CatmullRomCurve3(points.map(p => new THREE.Vector3(...p)), false, "centripetal");
      return { curve: c, at: u => { const q = c.getPointAt(Math.min(1, Math.max(0, u))); return [q.x, q.y, q.z]; } };
    },
    light(kind, at, intensity, color = "#fff", p = {}) {
      const l = kind === "spot" ? new THREE.SpotLight(color, intensity, p.distance || 0, p.angle || 0.6, p.penumbra ?? 0.6, 2)
        : kind === "dir" ? new THREE.DirectionalLight(color, intensity) : new THREE.PointLight(color, intensity, p.distance || 0, 2);
      l.position.copy(v(...at));
      if (p.target && l.target) { l.target.position.copy(v(...p.target)); scene.add(l.target); }
      if (p.shadow) { l.castShadow = true; l.shadow.mapSize.set(p.shadowSize || 2048, p.shadowSize || 2048); l.shadow.bias = -0.0004; l.shadow.normalBias = 0.02;
        if (l.shadow.camera.isOrthographicCamera) Object.assign(l.shadow.camera, { left: -12, right: 12, top: 12, bottom: -12, near: 0.5, far: 60 }); }
      scene.add(l); return l;
    },
    render() {
      const n = hh(world.t, cam.shake, cam.drift);
      camera.position.copy(v(cam.x + n[0], cam.y + n[1], cam.z + n[2]));
      camera.up.set(0, 1, 0); camera.lookAt(v(cam.tx + n[3], cam.ty + n[4], cam.tz + n[5]));
      if (cam.roll || n[6]) camera.rotateZ((cam.roll + n[6]) * Math.PI / 180);
      if (bokeh) {
        const d = cam.focus || Math.hypot(cam.x - cam.tx, cam.y - cam.ty, cam.z - cam.tz);
        bokeh.uniforms.focus.value = d; bokeh.uniforms.aperture.value = cam.aperture;
        bokeh.enabled = cam.aperture > 0;
      }
      const aspect = W / H, half = 18 / cam.lens;          // AUTO sensor fit: 36 mm across the larger side
      camera.fov = 2 * Math.atan(aspect >= 1 ? half / aspect : half) * 180 / Math.PI;
      camera.updateProjectionMatrix();
      o.beforeRender && o.beforeRender(world);
      composer.render();
    },
    /** A colour that comes out of the tone mapper as `css` (for a flat background that must match DOM cards): solves
     *  PBR Neutral (or passes through for AgX, which has no clean inverse) by fixed-point iteration. */
    flat(css) {
      const target = new THREE.Color(css), out = target.clone();
      if (renderer.toneMapping !== THREE.NeutralToneMapping) return out;
      const e = renderer.toneMappingExposure, f = c => neutral([c.r * e, c.g * e, c.b * e]);
      for (let i = 0; i < 60; i++) { const y = f(out); out.r += target.r - y[0]; out.g += target.g - y[1]; out.b += target.b - y[2]; }
      return out;
    },
    /** Draw on every timeline update and every seek (a seek to the current time fires no onUpdate). */
    attach(tl) {
      const prev = tl.eventCallback("onUpdate");
      tl.eventCallback("onUpdate", function () { world.t = tl.time(); world.render(); prev && prev.apply(this, arguments); });
      const seek = window.MS.seek;
      window.MS.seek = t => { const r = seek(t); world.t = tl.time(); world.render(); return r; };
      world.render();
      return world;
    },
  };
  return world;
}

// Khronos PBR Neutral, as three's NeutralToneMapping (linear in, linear out)
function neutral([r, g, b]) {
  const x = Math.min(r, g, b), off = x < 0.08 ? x - 6.25 * x * x : 0.04;
  r -= off; g -= off; b -= off;
  const peak = Math.max(r, g, b); if (peak < 0.76) return [r, g, b];
  const d = 0.24, np = 1 - d * d / (peak + d - 0.76), s = np / peak; r *= s; g *= s; b *= s;
  const k = 1 - 1 / (0.15 * (peak - np) + 1);
  return [r + (np - r) * k, g + (np - g) * k, b + (np - b) * k];
}

// Handheld camera noise: per channel a seeded sum of three sines at incommensurate frequencies (no repeat, no
// random state), position x/y/z, target x/y/z, roll (deg). shake ~ 1.3-3.1 Hz hand tremor, drift ~ 0.11-0.37 Hz
// breathing. Target moves less than position so the subject stays framed while the frame lives.
function handheld(seed) {
  const r = rng(seed * 977 + 3), ch = Array.from({ length: 7 }, () => ({
    f: [1.3 + r() * 0.6, 2.1 + r() * 0.7, 2.9 + r() * 0.2], g: [0.11 + r() * 0.06, 0.19 + r() * 0.08, 0.31 + r() * 0.06],
    p: Array.from({ length: 6 }, () => r() * Math.PI * 2) }));
  const w = [1, 1, 0.8, 0.35, 0.35, 0.3, 40];   // roll gets degrees per metre of shake
  return (t, shake, drift) => ch.map((c, i) => {
    if (!shake && !drift) return 0;
    const s = (Math.sin(t * c.f[0] * 6.283 + c.p[0]) * 0.55 + Math.sin(t * c.f[1] * 6.283 + c.p[1]) * 0.3 + Math.sin(t * c.f[2] * 6.283 + c.p[2]) * 0.15) * shake;
    const d = (Math.sin(t * c.g[0] * 6.283 + c.p[3]) * 0.6 + Math.sin(t * c.g[1] * 6.283 + c.p[4]) * 0.3 + Math.sin(t * c.g[2] * 6.283 + c.p[5]) * 0.1) * drift;
    return (s + d) * w[i];
  });
}

const wireMat = new THREE.MeshStandardMaterial({ color: 0x050505, roughness: 0.5 });

// a material multiplied by a tint (cached per material + tint): facade variety without new assets. Emissive and
// transparent materials keep their colour (signs, glass, lit rooms).
const tintCache = new Map();
function tinted(m, tint) {
  if (m.transparent || (m.emissive && m.emissive.getHex() !== 0)) return m;
  const key = m.uuid + "|" + tint;
  if (!tintCache.has(key)) { const c = m.clone(); c.color.multiply(new THREE.Color(tint)); tintCache.set(key, c); }
  return tintCache.get(key);
}

// building body: dark plaster with a seeded scatter of lit windows (one 4 x 2.8 m cell per window), UVs in metres
const massMats = new Map();
function massMat(seed = 1) {
  const k = seed % 4;
  if (massMats.has(k)) return massMats.get(k);
  const N = 16, S = 64, c = document.createElement("canvas"); c.width = c.height = N * S;
  const x = c.getContext("2d"), e = document.createElement("canvas"); e.width = e.height = N * S;
  const ex = e.getContext("2d"), r = rng(17 + k * 31);
  const tones = ["#3b3a39", "#45413c", "#33373b", "#3f3d3a"];
  x.fillStyle = tones[k]; x.fillRect(0, 0, N * S, N * S); ex.fillStyle = "#000"; ex.fillRect(0, 0, N * S, N * S);
  for (let i = 0; i < N; i++) for (let j = 0; j < N; j++) {
    const wx = i * S + S * 0.3, wy = j * S + S * 0.28, ww = S * 0.4, wh = S * 0.36, q = r();
    x.fillStyle = "#1b1c1f"; x.fillRect(wx, wy, ww, wh);
    if (q < 0.34) { ex.fillStyle = q < 0.12 ? "#ffb877" : q < 0.24 ? "#c9d8ff" : "#ffd7a8"; ex.globalAlpha = 0.45 + r() * 0.4; ex.fillRect(wx, wy, ww, wh); ex.globalAlpha = 1; }
  }
  const t = new THREE.CanvasTexture(c), te = new THREE.CanvasTexture(e);
  for (const tx of [t, te]) { tx.colorSpace = THREE.SRGBColorSpace; tx.wrapS = tx.wrapT = THREE.RepeatWrapping; tx.repeat.set(1 / (4 * N), 1 / (2.8 * N)); tx.anisotropy = 4; }
  const m = new THREE.MeshStandardMaterial({ map: t, emissiveMap: te, emissive: 0xffffff, emissiveIntensity: 0.5, roughness: 0.92 });
  massMats.set(k, m); return m;
}
// BoxGeometry UVs in metres (u along the face, v up), so one texture tiles at a fixed real size
function boxUV(g, w, h, d) {
  const uv = g.attributes.uv, dims = [[d, h], [d, h], [w, d], [w, d], [w, h], [w, h]];   // +x -x +y -y +z -z
  for (let f = 0; f < 6; f++) for (let i = 0; i < 4; i++) { const k = f * 4 + i; uv.setXY(k, uv.getX(k) * dims[f][0], uv.getY(k) * dims[f][1]); }
  uv.needsUpdate = true;
}
function rng(seed) { let s = seed >>> 0 || 1; return () => ((s = (s * 1664525 + 1013904223) >>> 0) / 4294967296); }

// a street's frame: local (x across, y along) -> world, by rot (deg about Z) and origin [x, y]
function frame(L) {
  const rot = L.rot || 0, a = rot * Math.PI / 180, [ox, oy] = L.origin || [0, 0], c = Math.cos(a), s = Math.sin(a);
  const pt = ([x, y, z = 0]) => [ox + x * c - y * s, oy + x * s + y * c, z];
  return { rot, pt, place: p => ({ ...p, at: pt(p.at || [0, 0, 0]), rot: (p.rot || 0) + rot }) };
}

// modules of one side: explicit entries win, null is an empty lot, undefined slots are generated from L.gen
// ({ seed, ground: [...], floors: [...], min, max, tints: [...] }); L.skip lists indices left empty (crossings).
function modules(L, side) {
  const n = L.count || Math.max((L.left || []).length, (L.right || []).length), out = [];
  const r = rng((L.gen?.seed || 1) * (side === "left" ? 7 : 13));
  for (let i = 0; i < n; i++) {
    let m = (L[side] || [])[i];
    if ((m === undefined || m === "gen") && L.gen) {
      const G = L.gen, pick = a => a[Math.floor(r() * a.length)];
      const nf = (G.min ?? 1) + Math.floor(r() * ((G.max ?? 3) - (G.min ?? 1) + 1));
      m = { ground: pick(G.ground), floors: Array.from({ length: nf }, () => pick(G.floors)), roof: G.roof || "parapet" };
      if (G.tints) m.tint = pick(G.tints);
    }
    if (L.skip && L.skip.includes(i)) m = null;
    out.push(m ?? null);
  }
  return out;
}

// bodies behind each module stack (from the back of the rooms to the block depth) + side walls at corners
function masses(L) {
  if (!L.depth) return [];
  const out = [], mod = L.module || 4, half = (L.width || 3.6) / 2, gh = L.groundH || 3.0, fh = L.floorH || 2.8, back = L.roomDepth || 3.1;
  for (const side of ["left", "right"]) {
    const s = side === "left" ? -1 : 1, M = modules(L, side);
    M.forEach((m, i) => {
      if (!m) return;
      const y = (L.start ?? 0) + mod * i + mod / 2, h = gh + fh * (m.floors || []).length + 0.02;
      const x0 = s * (half + back), x1 = s * (half + L.depth);
      out.push({ x: (x0 + x1) / 2, y, w: Math.abs(x1 - x0), h, d: mod, seed: i + (s > 0 ? 50 : 0) });
      for (const [nb, dy] of [[M[i - 1], -1], [M[i + 1], 1]]) {
        if (nb) continue;   // a corner: close the side between the facade and the body
        const xa = s * (half + 0.25), xb = s * (half + back);
        out.push({ x: (xa + xb) / 2, y: y + dy * (mod / 2 - 0.1), w: Math.abs(xb - xa), h, d: 0.2, seed: i + 3 });
      }
    });
  }
  return out;
}

// roof clutter for a module (seeded): condensers, tanks, antennas, stair houses on the deck
function clutter(L, side, i, m, r) {
  const out = [], s = side === "left" ? -1 : 1, half = (L.width || 3.6) / 2, mod = L.module || 4;
  const y = (L.start ?? 0) + mod * i + mod / 2, z = (L.groundH || 3.0) + (L.floorH || 2.8) * (m.floors || []).length + 0.06;
  const rot = side === "left" ? 90 : -90, at = (u, w) => [s * (half + u), y + w, z];   // u: depth into the block
  const q = r();
  if (q < 0.42) out.push({ asset: "roof-ac", at: at(2.2 + r() * 2.5, (r() - 0.5) * 1.2), rot: rot + (r() < 0.5 ? 0 : 90) });
  else if (q < 0.62) out.push({ asset: "roof-tank", at: at(3.5 + r() * 1.5, (r() - 0.5) * 0.8), rot: rot + 90 * Math.floor(r() * 4) });
  else if (q < 0.74) out.push({ asset: "stair-house", at: at(4.2, (r() - 0.5) * 0.6), rot: rot + 180 });
  if (r() < 0.22) out.push({ asset: "roof-antenna", at: at(1.6 + r() * 3, (r() - 0.5) * 2), rot: rot + r() * 360 });
  return out;
}

function place(obj, p) {
  if (p.at) obj.position.copy(v(...p.at));
  if (p.rot) obj.rotation.y = p.rot * Math.PI / 180;
  if (p.scale) obj.scale.setScalar(p.scale);
}

// dusk gradient background (sky colour stops from the horizon up), as a canvas texture
function skyTexture(stops) {
  const c = document.createElement("canvas"); c.width = 4; c.height = 256;
  const x = c.getContext("2d"), g = x.createLinearGradient(0, 256, 0, 0);
  for (const [at, col] of stops) g.addColorStop(at, col);
  x.fillStyle = g; x.fillRect(0, 0, 4, 256);
  const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; t.mapping = THREE.EquirectangularReflectionMapping;
  return t;
}

// ---------------------------------------------------------------- layout JSON (shared with blender/kit_scene.py)
// { kit, width: 3.6, start: -12, module: 4, ground: { from, to }, left: [module...], right: [module...],
//   items: [{ asset, at:[x,y,z], rot, scale } | { asset, wall: "left"|"right", y, z, out: 0 }], poles: [[x, y], ...] }
// module: { ground: "shopfront-kissa", floors: ["facade-plaster", ...], roof: "parapet", gap: 0 } or null (an empty lot)
export function expand(L) {
  const out = [], mod = L.module || 4, half = (L.width || 3.6) / 2, gh = L.groundH || 3.0, fh = L.floorH || 2.8;
  const r = rng(L.gen?.seed || 3);
  for (const side of ["left", "right"]) {
    const s = side === "left" ? -1 : 1, rot = side === "left" ? 90 : -90;
    modules(L, side).forEach((m, i) => {
      if (!m) return;
      const y = (L.start ?? 0) + mod * i + mod / 2, x = s * half;
      const P = (asset, z) => ({ asset, at: [x, y, z], rot, ...(m.tint ? { tint: m.tint } : {}), ...(m.lights !== undefined ? { lights: m.lights } : {}) });
      if (m.ground) out.push(P(m.ground, 0));
      (m.floors || []).forEach((f, k) => out.push(P(f, gh + fh * k)));
      const top = gh + fh * (m.floors || []).length;
      if (m.roof) out.push(P(m.roof, top));
      if (L.depth) { out.push({ asset: "roof-deck", at: [x, y, top], rot }); if (L.clutter !== false) out.push(...clutter(L, side, i, m, r)); }
    });
  }
  if (L.ground) for (let y = L.ground.from; y < L.ground.to; y += 4) {
    const c = y + 2;
    if ((L.ground.skip || []).some(([a, b]) => c > a && c < b)) continue;
    out.push({ asset: (L.ground.tiles || {})[c] || L.ground.tile || "ground-asphalt-wet", at: [0, c, 0], rot: (L.ground.rots || {})[c] || 0 });
  }
  for (const it of L.items || []) {
    if (it.wall) {
      const s = it.wall === "left" ? -1 : 1;
      out.push({ ...it, at: [s * (half - (it.out || 0)), it.y, it.z || 0], rot: it.rot ?? (s < 0 ? 90 : -90) });
    } else out.push(it);
  }
  for (const [x, y] of L.poles || []) out.push({ asset: "utility-pole", at: [x, y, 0], rot: 0 });   // crossarms across the street
  return out;
}

// wire spans between consecutive poles (from the crossarm insulators, meta.anchors), plus service drops to the walls
export function wires(L) {
  const P = L.poles || [], spans = [];
  const tops = ([x, y]) => [[-0.6, 9.05], [-0.2, 9.05], [0.2, 9.05], [0.6, 9.05]].map(([d, z]) => [x + d, y, z]);
  for (let i = 0; i + 1 < P.length; i++) { const a = tops(P[i]), b = tops(P[i + 1]); for (let k = 0; k < 4; k++) spans.push([a[k], b[k]]); }
  const half = (L.width || 3.6) / 2;
  P.forEach(([x, y], i) => { for (let k = 0; k < 2; k++) spans.push([[x, y, 8.3], [-Math.sign(x) * half, y + (k ? 1.6 : -1.3), 5.6 + k]]); });
  return spans;
}

if (window.MS) Object.assign(window.MS, { three, threeLayout: expand });
