// Plates: still images (and depth maps) from a local ComfyUI, written where the studio's canvas loader expects them.
//
//   scenes/<scene>/plates.json   [{ name, prompt, w, h, seed, depth?: true, steps?: 4,
//                                   upscale?: true, gen?: [w, h], denoise?: 0.3,    hi-res: gen ~1 MP, ESRGAN x4,
//                                                                                    lanczos to w x h, FLUX detail pass
//                                   from?: "<plate>", crop?: [cx, cy, zoom],         a closer view cut from another
//                                                                                    plate and re-detailed (zoom chains)
//                                   fix?: [{ rect: [x, y, w, h], prompt, denoise? }] }]  masked repaints (brand marks,
//                                                                                    garbled text), in order
//   scenes/<scene>/plates/<name>.png         the plate
//   scenes/<scene>/plates/<name>.depth.png   its depth map (depth: true)
//   scenes/<scene>/plates/<name>.json        { w, h, from?, rect?: [x, y, w, h] as fractions of the parent }: where a
//                                            derived plate sits inside its parent, to register a zoom
//   scenes/<scene>/plates/<name>/####.jpg    video frames (video: { frames, from }): not built yet, see AGENTS.md
//
// Cache: .ms/plates-cache.json maps a hash of (prompt, seed, size, steps, workflow, depth) to the file it made.
// A plate whose hash is unchanged and whose file still exists is not queued again.

import fs from "node:fs";
import path from "node:path";
import crypto from "node:crypto";
import { fileURLToPath } from "node:url";

const here = path.dirname(fileURLToPath(import.meta.url));
const COMFY_DIR = process.env.COMFY_DIR || "D:\\tools\\ComfyUI";
const COMFY_URL = process.env.COMFY_URL || "http://127.0.0.1:8188";
const WORKFLOW = path.join(here, "comfy", "flux-still.json");
const WORKFLOWS = {
  still: WORKFLOW,
  hires: path.join(here, "comfy", "flux-hires.json"),
  img2img: path.join(here, "comfy", "flux-img2img.json"),
  fix: path.join(here, "comfy", "flux-fix.json"),
};
const UPSCALER = process.env.MS_UPSCALER || "RealESRGAN_x4plus.pth"; // BSD-3 (xinntao/Real-ESRGAN v0.1.0)
const workflowOf = p => p.from ? WORKFLOWS.img2img : p.upscale ? WORKFLOWS.hires : WORKFLOWS.still;

// Width and height from a PNG header (no decoder needed).
function pngSize(file) {
  const b = fs.readFileSync(file);
  if (b.readUInt32BE(12) !== 0x49484452) throw new Error(`${file} is not a PNG`);
  return { w: b.readUInt32BE(16), h: b.readUInt32BE(20) };
}

// Generation size of a hi-res plate: the target's aspect at about 1 MP (FLUX's native area), multiples of 16.
function genSize(p) {
  if (p.gen) return { gw: up16(p.gen[0]), gh: up16(p.gen[1]) };
  const k = Math.sqrt((1024 * 1024) / (p.w * p.h));
  return { gw: up16(p.w * k), gh: up16(p.h * k) };
}

// Crop rect in the parent's pixels for crop: [cx, cy, zoom] (centre as fractions, zoom = parent width / crop
// width), at the child's aspect, clamped inside the parent.
export function cropRect(parent, p) {
  const [cx, cy, zoom] = p.crop || [0.5, 0.5, 2];
  let cw = Math.round(parent.w / zoom), ch = Math.round(cw * p.h / p.w);
  if (ch > parent.h) { ch = parent.h; cw = Math.round(ch * p.w / p.h); }
  const x = Math.min(Math.max(0, Math.round(cx * parent.w - cw / 2)), parent.w - cw);
  const y = Math.min(Math.max(0, Math.round(cy * parent.h - ch / 2)), parent.h - ch);
  return { x, y, cw, ch };
}
const SCENES = path.join(here, "..", "scenes");

// Stop here if the server is not answering: say how to start it and exit non-zero.
export async function serverUp(url = COMFY_URL) {
  try {
    const r = await fetch(`${url}/system_stats`, { signal: AbortSignal.timeout(3000) });
    return r.ok;
  } catch { return false; }
}

export function startHint() {
  return [
    `ComfyUI is not running at ${COMFY_URL}.`,
    `Start it (localhost only):  node bin/ms.mjs comfy start`,
    `or by hand:  cd "${COMFY_DIR}" && .venv\\Scripts\\python.exe main.py --listen 127.0.0.1 --port 8188 --disable-auto-launch`,
  ].join("\n");
}

function fillWorkflow(tpl, vars) {
  const walk = v => {
    if (typeof v === "string") {
      const m = v.match(/^\$(\w+)$/);
      if (m) {
        if (!(m[1] in vars)) throw new Error(`workflow placeholder $${m[1]} has no value`);
        return vars[m[1]];
      }
      return v;
    }
    if (Array.isArray(v)) return v.map(walk);
    if (v && typeof v === "object") return Object.fromEntries(Object.entries(v).map(([k, x]) => [k, walk(x)]));
    return v;
  };
  return walk(tpl);
}

// FLUX.1-schnell wants multiples of 16; the result is scaled to the requested size.
const up16 = n => Math.ceil(n / 16) * 16;

export function buildGraph(plate, { workflow = workflowOf(plate), extra = {} } = {}) {
  const tpl = JSON.parse(fs.readFileSync(workflow, "utf8"));
  const prefix = `ms-plates/${plate.scene}/${plate.name}`;
  const hi = plate.upscale || plate.from;
  return fillWorkflow(tpl, {
    prompt: plate.prompt,
    seed: plate.seed,
    steps: plate.steps ?? 4,
    ...(hi ? genSize(plate) : { gw: up16(plate.w), gh: up16(plate.h) }),
    w: plate.w,
    h: plate.h,
    rw: up16(plate.w),
    rh: up16(plate.h),
    steps2: plate.steps2 ?? 4,
    denoise: plate.denoise ?? (plate.from ? 0.45 : 0.3),
    upscaler: UPSCALER,
    prefix,
    prefix_depth: `${prefix}.depth`,
    ...extra,
  });
}

export function cacheKey(plate, parentKey = null) {
  const wf = fs.readFileSync(workflowOf(plate));
  return crypto.createHash("sha256").update(JSON.stringify({
    prompt: plate.prompt, seed: plate.seed, w: plate.w, h: plate.h,
    steps: plate.steps ?? 4, depth: !!plate.depth,
    upscale: !!plate.upscale, gen: plate.gen ?? null, denoise: plate.denoise ?? null, steps2: plate.steps2 ?? null,
    from: plate.from ?? null, crop: plate.crop ?? null, parentKey,
    fix: plate.fix ?? null, fixWorkflow: plate.fix ? crypto.createHash("sha256").update(fs.readFileSync(WORKFLOWS.fix)).digest("hex") : null,
    upscaler: (plate.upscale || plate.from) ? UPSCALER : null,
    model: "flux1-schnell-Q4_K_S.gguf+clip_l+t5xxl_fp8_e4m3fn+ae",
    depthModel: "depth_anything_v2_vits_fp32",
    workflow: crypto.createHash("sha256").update(wf).digest("hex"),
  })).digest("hex").slice(0, 24);
}

async function queue(graph, clientId) {
  const r = await fetch(`${COMFY_URL}/prompt`, {
    method: "POST", headers: { "content-type": "application/json" },
    body: JSON.stringify({ prompt: graph, client_id: clientId }),
  });
  const j = await r.json();
  if (!r.ok || j.error) throw new Error(`ComfyUI rejected the graph: ${JSON.stringify(j.error || j.node_errors || j).slice(0, 600)}`);
  return j.prompt_id;
}

// Lowest free VRAM ComfyUI reports while a prompt runs, for the peak-use figure ms plates prints.
let vramMinFree = Infinity, vramTotal = 0;
async function sampleVram() {
  try {
    const d = (await (await fetch(`${COMFY_URL}/system_stats`)).json()).devices?.[0];
    if (d) { vramTotal = d.vram_total; vramMinFree = Math.min(vramMinFree, d.vram_free); }
  } catch {}
}

async function upload(file, name) {
  const fd = new FormData();
  fd.append("image", new Blob([fs.readFileSync(file)], { type: "image/png" }), name);
  fd.append("subfolder", "ms-plates");
  fd.append("overwrite", "true");
  const r = await fetch(`${COMFY_URL}/upload/image`, { method: "POST", body: fd });
  if (!r.ok) throw new Error(`upload of ${file} failed: HTTP ${r.status}`);
  const j = await r.json();
  return j.subfolder ? `${j.subfolder}/${j.name}` : j.name;
}

async function waitFor(promptId, timeoutMs) {
  const t0 = Date.now();
  while (Date.now() - t0 < timeoutMs) {
    await new Promise(r => setTimeout(r, 700));
    await sampleVram();
    const r = await fetch(`${COMFY_URL}/history/${promptId}`);
    const h = (await r.json())[promptId];
    if (!h) continue;
    if (h.status?.status_str === "error") {
      const msg = (h.status.messages || []).find(m => m[0] === "execution_error")?.[1];
      throw new Error(`ComfyUI failed: ${msg ? `${msg.exception_type}: ${msg.exception_message}`.slice(0, 600) : "see the ComfyUI console"}`);
    }
    if (h.outputs) return h.outputs;
  }
  throw new Error(`timed out after ${timeoutMs / 1000}s waiting for ComfyUI`);
}

async function download(entry, dest) {
  const r = await fetch(`${COMFY_URL}/view?filename=${encodeURIComponent(entry.filename)}&subfolder=${encodeURIComponent(entry.subfolder || "")}&type=${entry.type || "output"}`);
  if (!r.ok) throw new Error(`could not fetch ${entry.filename}: HTTP ${r.status}`);
  fs.mkdirSync(path.dirname(dest), { recursive: true });
  fs.writeFileSync(dest, Buffer.from(await r.arrayBuffer()));
}

function loadCache(file) {
  try { return JSON.parse(fs.readFileSync(file, "utf8")); } catch { return {}; }
}

// Generate the plates of one scene. Returns [{ name, status: "cached"|"made", files, ms }].
export async function runPlates(scene, { only, force = false, timeoutMs = 20 * 60 * 1000 } = {}) {
  const dir = path.join(SCENES, scene);
  const listFile = path.join(dir, "plates.json");
  if (!fs.existsSync(listFile)) throw new Error(`no ${path.relative(process.cwd(), listFile)} (a JSON list of { name, prompt, w, h, seed, depth? })`);
  let list = JSON.parse(fs.readFileSync(listFile, "utf8"));
  if (only) list = list.filter(p => p.name === only);
  if (!list.length) throw new Error(only ? `no plate named "${only}" in plates.json` : "plates.json is empty");

  if (!(await serverUp())) throw new Error(startHint());

  const cacheFile = path.join(here, "..", ".ms", "plates-cache.json");
  const cache = loadCache(cacheFile);
  const out = [];
  const all = JSON.parse(fs.readFileSync(listFile, "utf8"));
  const find = name => {
    const q = all.find(x => x.name === name);
    if (!q) throw new Error(`plates.json: a plate comes from "${name}", which is not in the list`);
    return q;
  };
  const keys = {};
  const keyOf = (p, seen = new Set()) => {
    if (keys[p.name]) return keys[p.name];
    if (seen.has(p.name)) throw new Error(`plates.json: "${p.name}" derives from itself`);
    seen.add(p.name);
    const parentKey = p.from ? keyOf(find(p.from), seen) : null;
    return (keys[p.name] = cacheKey({ ...p, scene }, parentKey));
  };
  // Parents first, so a derived plate reads the fresh parent.
  const level = p => (p.from ? 1 + level(find(p.from)) : 0);
  list = [...list].sort((a, b) => level(a) - level(b));

  for (const p of list) {
    const plate = { ...p, scene };
    const key = keyOf(p);
    const outDir = path.join(dir, "plates");
    const png = path.join(outDir, `${p.name}.png`);
    const depthPng = path.join(outDir, `${p.name}.depth.png`);
    const hit = cache[`${scene}/${p.name}`];
    const haveAll = fs.existsSync(png) && (!p.depth || fs.existsSync(depthPng));
    if (!force && hit?.key === key && haveAll) { out.push({ name: p.name, status: "cached", files: [png] }); continue; }

    const t0 = Date.now();
    const extra = {};
    const meta = { w: p.w, h: p.h };
    if (p.from) {
      const parentPng = path.join(outDir, `${p.from}.png`);
      if (!fs.existsSync(parentPng)) throw new Error(`"${p.name}" needs ${p.from}.png first (ms plates ${scene} --only ${p.from})`);
      const ps = pngSize(parentPng);
      const r = cropRect(ps, p);
      Object.assign(extra, { image: await upload(parentPng, `${scene}--${p.from}.png`), cx: r.x, cy: r.y, cw: r.cw, ch: r.ch });
      Object.assign(meta, { from: p.from, rect: [r.x / ps.w, r.y / ps.h, r.cw / ps.w, r.ch / ps.h] });
    }
    vramMinFree = Infinity;
    const graph = buildGraph(plate, { extra });
    if (!p.depth) { delete graph["10"]; delete graph["11"]; delete graph["12"]; }
    const id = await queue(graph, `ms-plates-${process.pid}`);
    const outputs = await waitFor(id, timeoutMs);
    const files = [];
    const pick = (node) => outputs[node]?.images?.[0];
    if (pick("9")) { await download(pick("9"), png); files.push(png); }
    if (p.depth && pick("12")) { await download(pick("12"), depthPng); files.push(depthPng); }
    // fix: masked repaints of regions (a brand mark, garbled text, a broken hand), applied in order on the result
    for (const [i, f] of (p.fix || []).entries()) {
      const { w: W, h: H } = pngSize(png);
      const [fx, fy, fw, fh] = f.rect.map((v, k) => Math.round(v * (k % 2 ? H : W)));
      const g = fillWorkflow(JSON.parse(fs.readFileSync(WORKFLOWS.fix, "utf8")), {
        prompt: f.prompt, seed: f.seed ?? p.seed + 100 + i, steps2: f.steps ?? 4, denoise: f.denoise ?? 0.85,
        image: await upload(png, `${scene}--${p.name}-fix.png`), w: W, h: H, fx, fy, fw, fh,
        prefix: `ms-plates/${scene}/${p.name}.fix${i}`, prefix_depth: `ms-plates/${scene}/${p.name}.fix${i}.depth`,
      });
      const last = i === p.fix.length - 1;
      if (!(p.depth && last)) { delete g["10"]; delete g["11"]; delete g["12"]; }
      const o = await waitFor(await queue(g, `ms-plates-${process.pid}`), timeoutMs);
      await download(o["9"].images[0], png);
      if (p.depth && last) await download(o["12"].images[0], depthPng);
    }
    fs.writeFileSync(path.join(outDir, `${p.name}.json`), JSON.stringify(meta));
    const vramGB = vramTotal && vramMinFree < Infinity ? +((vramTotal - vramMinFree) / 2 ** 30).toFixed(1) : null;
    cache[`${scene}/${p.name}`] = { key, files, at: new Date().toISOString(), ms: Date.now() - t0, vramGB };
    fs.mkdirSync(path.dirname(cacheFile), { recursive: true });
    fs.writeFileSync(cacheFile, JSON.stringify(cache, null, 2));
    out.push({ name: p.name, status: "made", files, ms: Date.now() - t0, vramGB });
  }
  return out;
}

// ms comfy start: detached ComfyUI on 127.0.0.1 (no-op when it already answers).
export async function startComfy() {
  if (await serverUp()) return { already: true };
  const py = path.join(COMFY_DIR, ".venv", "Scripts", "python.exe");
  if (!fs.existsSync(py)) throw new Error(`no ComfyUI venv at ${py} (set COMFY_DIR)`);
  const { spawn } = await import("node:child_process");
  const log = fs.openSync(path.join(here, "..", ".ms", "comfy.log"), "a");
  const child = spawn(py, ["main.py", "--listen", "127.0.0.1", "--port", "8188", "--disable-auto-launch"],
    { cwd: COMFY_DIR, detached: true, stdio: ["ignore", log, log], windowsHide: true });
  child.unref();
  for (let i = 0; i < 180; i++) {
    await new Promise(r => setTimeout(r, 1000));
    if (await serverUp()) return { already: false, pid: child.pid };
  }
  throw new Error(`ComfyUI did not answer within 3 min; see .ms/comfy.log`);
}
