# Motion Studio 3D asset helpers (Blender 5.2). Shared by the kit builders (blender/kits/*.py), build_kit.py and
# kit_scene.py. Everything an asset needs to work in BOTH Blender and three.js lives here:
#   - textures are baked to plain UV image maps (numpy), never procedural nodes, so the GLB looks like the .blend
#   - one mesh per asset (parts joined, modifiers applied), lights kept as children (KHR_lights_punctual)
#   - convention: Z up, metres, pivot = centre-bottom-front, the front faces -Y (glTF: +Z, toward a default camera)
import bpy, bmesh, math, os, json, random, time
import numpy as np
from mathutils import Vector, Matrix

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
LIB = os.environ.get("MS_ASSETS3D") or os.path.join(ROOT, "assets3d")
SRC = os.path.join(LIB, "_src")          # raw downloads (Poly Haven CC0)
TEX = os.path.join(LIB, "_textures")     # processed 1k maps shared by a kit
FONT_JP = r"C:\Windows\Fonts\YuGothB.ttc"


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    import addon_utils
    addon_utils.enable("cycles", default_set=True)
    for m in list(bpy.data.materials): bpy.data.materials.remove(m)
    bpy.context.preferences.filepaths.save_version = 0   # no .blend1 backups in the library
    return bpy.context.scene


# ---------------------------------------------------------------- images (numpy)
def read_px(path, size=None, cs="sRGB"):
    im = bpy.data.images.load(path, check_existing=False); im.colorspace_settings.name = cs
    if size and (im.size[0] != size or im.size[1] != size): im.scale(size, size)
    w, h = im.size; a = np.empty(w * h * 4, np.float32); im.pixels.foreach_get(a)
    bpy.data.images.remove(im)
    return a.reshape(h, w, 4)


def write_px(path, arr, cs="sRGB", fmt=None):
    h, w = arr.shape[:2]
    if arr.shape[2] == 3: arr = np.concatenate([arr, np.ones((h, w, 1), np.float32)], 2)
    im = bpy.data.images.new(os.path.basename(path), w, h, alpha=False)
    im.colorspace_settings.name = cs
    im.pixels.foreach_set(np.clip(arr, 0, 1).astype(np.float32).ravel())
    os.makedirs(os.path.dirname(path), exist_ok=True)
    im.filepath_raw = path; im.file_format = fmt or ("PNG" if path.endswith(".png") else "JPEG")
    im.save(); bpy.data.images.remove(im)
    return path


def periodic_noise(n, scale, seed):
    """Tileable smooth noise in 0..1: white noise low-passed in Fourier space (wraps on both axes)."""
    rng = np.random.default_rng(seed); f = np.fft.fft2(rng.standard_normal((n, n)))
    k = np.fft.fftfreq(n)[:, None] ** 2 + np.fft.fftfreq(n)[None, :] ** 2
    v = np.real(np.fft.ifft2(f * np.exp(-k * (n / scale) ** 2 * 4)))
    return (v - v.min()) / (v.max() - v.min() + 1e-9)


def smoothstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)


def tex_set(src, key=None, size=1024, tint=(1, 1, 1), rough=(0.3, 0.9), wet=None, force=False):
    """Poly Haven texture set _src/polyhaven/<src>/ -> _textures/<key>_{base,rough,nor}. tint multiplies the colour,
    rough remaps the roughness map, wet = {puddles: 0..1, dark: 0..1, seed} darkens, glosses and flattens."""
    key = key or src
    out = {k: os.path.join(TEX, f"{key}_{k}.{'png' if k == 'nor' else 'jpg'}") for k in ("base", "rough", "nor")}
    if not force and all(os.path.exists(p) for p in out.values()): return out
    d = os.path.join(SRC, "polyhaven", src)
    base = read_px(os.path.join(d, "Diffuse_2k.jpg"), size)[..., :3] * np.array(tint, np.float32)
    r = read_px(os.path.join(d, "Rough_2k.jpg"), size, "Non-Color")[..., :1]
    r = rough[0] + (rough[1] - rough[0]) * r
    nor = read_px(os.path.join(d, "nor_gl_2k.jpg"), size, "Non-Color")[..., :3]
    if wet:
        n = base.shape[0]
        m = 0.65 * periodic_noise(n, 3.0, wet.get("seed", 7)) + 0.35 * periodic_noise(n, 9.0, wet.get("seed", 7) + 1)
        thr = 1 - wet.get("puddles", 0.35)
        pud = smoothstep(thr - 0.03, thr + 0.03, m)[..., None]                  # 1 = standing water
        damp = smoothstep(thr - 0.25, thr, m)[..., None]                        # wet rim around a puddle
        base = base * (1 - wet.get("dark", 0.45) * (0.6 + 0.4 * damp)) * (1 - 0.55 * pud)
        r = r * (1 - 0.5 * damp) * (1 - pud) + 0.02 * pud
        flat = np.array([0.5, 0.5, 1.0], np.float32)
        nor = nor * (1 - pud) + flat * pud
    write_px(out["base"], base); write_px(out["rough"], np.repeat(r, 3, 2), "Non-Color")
    write_px(out["nor"], nor, "Non-Color")
    return out


def gen_tex(key, fn, size=512, cs="sRGB", force=False):
    """A generated map: fn(u, v) -> (h, w, 3) array, u/v in 0..1 grids. Cached in _textures/<key>.png."""
    p = os.path.join(TEX, key + ".png")
    if force or not os.path.exists(p):
        v, u = np.mgrid[0:size, 0:size].astype(np.float32) / size
        write_px(p, fn(u, 1 - v).astype(np.float32), cs)  # v up, as Blender UVs
    return p


# ---------------------------------------------------------------- materials (glTF-clean node graphs)
def _img_node(N, path, cs):
    n = N.new("ShaderNodeTexImage"); n.image = bpy.data.images.load(path, check_existing=True)
    n.image.colorspace_settings.name = cs; return n


def mat_tex(name, t, metal=0.0, normal=1.0, emit=None, strength=0.0):
    """PBR material from a tex_set() dict. UVs carry the world scale (see uv_box)."""
    m = bpy.data.materials.get(name)
    if m: return m
    m = bpy.data.materials.new(name); N = m.node_tree.nodes; L = m.node_tree.links; b = N["Principled BSDF"]
    L.new(_img_node(N, t["base"], "sRGB").outputs["Color"], b.inputs["Base Color"])
    L.new(_img_node(N, t["rough"], "Non-Color").outputs["Color"], b.inputs["Roughness"])
    nm = N.new("ShaderNodeNormalMap"); nm.inputs["Strength"].default_value = normal
    L.new(_img_node(N, t["nor"], "Non-Color").outputs["Color"], nm.inputs["Color"]); L.new(nm.outputs["Normal"], b.inputs["Normal"])
    b.inputs["Metallic"].default_value = metal
    if emit:
        b.inputs["Emission Color"].default_value = (*emit, 1); b.inputs["Emission Strength"].default_value = strength
    return m


def mat(name, color, rough=0.5, metal=0.0, emit=None, strength=0.0, alpha=1.0, base_tex=None, emit_tex=None, coat=0.0):
    """Flat PBR material. emit_tex drives the emission colour (strength still applies): glTF emissiveTexture."""
    m = bpy.data.materials.get(name)
    if m: return m
    m = bpy.data.materials.new(name); N = m.node_tree.nodes; L = m.node_tree.links; b = N["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1); b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal; b.inputs["Coat Weight"].default_value = coat
    if base_tex: L.new(_img_node(N, base_tex, "sRGB").outputs["Color"], b.inputs["Base Color"])
    if emit or emit_tex:
        b.inputs["Emission Color"].default_value = (*(emit or (1, 1, 1)), 1); b.inputs["Emission Strength"].default_value = strength
        if emit_tex: L.new(_img_node(N, emit_tex, "sRGB").outputs["Color"], b.inputs["Emission Color"])
    if alpha < 1:
        b.inputs["Alpha"].default_value = alpha
        try: m.surface_render_method = "BLENDED"
        except Exception: pass
    return m


# ---------------------------------------------------------------- geometry
_coll = None
def collection(name):
    """Every part made after this goes into collection `name` (the asset)."""
    global _coll
    c = bpy.data.collections.new(name); bpy.context.scene.collection.children.link(c); _coll = c; return c


def _link(o):
    (_coll or bpy.context.scene.collection).objects.link(o); return o


def uv_box(me, tile=1.0, off=(0, 0, 0)):
    """World-scale box UVs: each face projects along its dominant axis, 1 UV unit = `tile` metres."""
    bm = bmesh.new(); bm.from_mesh(me)
    uv = bm.loops.layers.uv.verify()
    for f in bm.faces:
        n = f.normal; ax = max(range(3), key=lambda i: abs(n[i]))
        for l in f.loops:
            c = l.vert.co + Vector(off)
            a, b = {0: (c.y, c.z), 1: (c.x, c.z), 2: (c.x, c.y)}[ax]
            l[uv].uv = (a / tile, b / tile)
    bm.to_mesh(me); bm.free()


def mesh_obj(name, bm, mat_=None, tile=1.0, uv=True):
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    if uv: uv_box(me, tile)
    o = bpy.data.objects.new(name, me)
    if mat_: me.materials.append(mat_)
    return _link(o)


def box(name, lo, hi, mat_=None, bevel=0.0, tile=1.0):
    """Axis-aligned box from corner lo to corner hi (metres)."""
    lo, hi = Vector(lo), Vector(hi); bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts: v.co = Vector(((lo.x + hi.x) / 2 + v.co.x * (hi.x - lo.x), (lo.y + hi.y) / 2 + v.co.y * (hi.y - lo.y),
                                      (lo.z + hi.z) / 2 + v.co.z * (hi.z - lo.z)))
    o = mesh_obj(name, bm, mat_, tile)
    if bevel:
        b = o.modifiers.new("bv", "BEVEL"); b.width = bevel; b.segments = 2; b.limit_method = "ANGLE"
    return o


def cbox(name, c, s, mat_=None, bevel=0.0, tile=1.0):
    """Box by centre and size."""
    c, s = Vector(c), Vector(s)
    return box(name, c - s / 2, c + s / 2, mat_, bevel, tile)


def cyl(name, p0, p1, r, mat_=None, seg=16, r1=None, caps=True, smooth=True, tile=1.0):
    """Cylinder (or cone with r1) from p0 to p1."""
    p0, p1 = Vector(p0), Vector(p1); d = p1 - p0; bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=caps, segments=seg, radius1=r, radius2=r if r1 is None else r1, depth=d.length,
                          calc_uvs=False)
    rot = Vector((0, 0, 1)).rotation_difference(d.normalized()).to_matrix().to_4x4()
    bmesh.ops.transform(bm, matrix=Matrix.Translation((p0 + p1) / 2) @ rot, verts=bm.verts)
    if smooth:
        for f in bm.faces: f.smooth = len(f.verts) == 4
    return mesh_obj(name, bm, mat_, tile)


def sphere(name, c, r, mat_=None, seg=32, rings=16, scale=(1, 1, 1)):
    bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=rings, radius=1, calc_uvs=True)
    for v in bm.verts: v.co = Vector((c[0] + v.co.x * r * scale[0], c[1] + v.co.y * r * scale[1], c[2] + v.co.z * r * scale[2]))
    for f in bm.faces: f.smooth = True
    return mesh_obj(name, bm, mat_, uv=False)


def tube(name, pts, r, mat_=None, seg=6):
    """A cable through 3D points (a curve with bevel, turned into a mesh at finalize)."""
    cu = bpy.data.curves.new(name, "CURVE"); cu.dimensions = "3D"; cu.bevel_depth = r; cu.bevel_resolution = max(0, seg // 4 - 1)
    sp = cu.splines.new("POLY"); sp.points.add(len(pts) - 1)
    for i, p in enumerate(pts): sp.points[i].co = (*p, 1)
    if mat_: cu.materials.append(mat_)
    return _link(bpy.data.objects.new(name, cu))


def sag(p0, p1, s, n=16):
    p0, p1 = Vector(p0), Vector(p1)
    return [tuple(p0.lerp(p1, i / n) - Vector((0, 0, s * 4 * (i / n) * (1 - i / n)))) for i in range(n + 1)]


def text(name, body, loc, size, mat_, rot=(math.pi / 2, 0, 0), extrude=0.003, vertical=False, font=FONT_JP, align="CENTER"):
    """Real glyph geometry (Japanese font). vertical stacks characters top to bottom (tategaki)."""
    if vertical: body = body.replace("ー", "｜").replace("～", "≀")  # tategaki forms of the long-vowel mark and wave dash
    cu = bpy.data.curves.new(name, "FONT"); cu.body = "\n".join(body) if vertical else body
    cu.font = bpy.data.fonts.load(font, check_existing=True); cu.size = size; cu.extrude = extrude
    cu.align_x = align; cu.align_y = "CENTER"; cu.space_line = 1.02
    o = bpy.data.objects.new(name, cu); o.location = loc; o.rotation_euler = rot
    if mat_: cu.materials.append(mat_)
    return _link(o)


def light(name, kind, loc, energy, color, radius=0.1):
    d = bpy.data.lights.new(name, kind); d.energy = energy; d.color = color; d.shadow_soft_size = radius
    o = bpy.data.objects.new(name, d); o.location = loc; return _link(o)


# ---------------------------------------------------------------- finalize: one mesh, lights as children
def _bake(o, dg):
    ev = o.evaluated_get(dg); me = bpy.data.meshes.new_from_object(ev, preserve_all_data_layers=True, depsgraph=dg)
    n = bpy.data.objects.new(o.name, me); n.matrix_world = o.matrix_world.copy()
    for c in o.users_collection: c.objects.link(n)
    bpy.data.objects.remove(o); return n


def finalize(coll, name, cast_shadow=True):
    """Apply modifiers, turn curves/text into meshes, join every mesh into one object `name` with its transform
    applied (pivot = asset origin), parent the lights."""
    dg = bpy.context.evaluated_depsgraph_get()
    parts = [o for o in coll.objects if o.type in ("MESH", "CURVE", "FONT")]
    baked = []
    for o in parts:  # bake everything first: removing a parent before its children are read would move them
        ev = o.evaluated_get(dg); me = bpy.data.meshes.new_from_object(ev, preserve_all_data_layers=True, depsgraph=dg)
        me.transform(o.matrix_world); n = bpy.data.objects.new(o.name, me); coll.objects.link(n); baked.append(n)
    for o in parts: bpy.data.objects.remove(o)
    for o in [o for o in coll.objects if o.type == "EMPTY"]:
        for ch in o.children: ch.matrix_world = ch.matrix_world.copy()
    root = baked[0]
    if len(baked) > 1:
        with bpy.context.temp_override(active_object=root, selected_editable_objects=baked, object=root):
            bpy.ops.object.join()
    root.name = name; root.data.name = name
    root.visible_shadow = cast_shadow
    for o in list(coll.objects):
        if o.type == "LIGHT":
            mw = o.matrix_world.copy(); o.parent = root; o.matrix_world = mw
        elif o.type == "EMPTY":
            bpy.data.objects.remove(o)
    bpy.context.view_layer.update()
    return root


def tris(o):
    return sum(len(p.vertices) - 2 for p in o.data.polygons) if o.type == "MESH" else 0


def bbox(objs):
    pts = [o.matrix_world @ Vector(c) for o in objs if o.type == "MESH" for c in o.bound_box]
    lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    return lo, hi


# ---------------------------------------------------------------- export, preview, metadata
def _glb_json(path):
    b = open(path, "rb").read(); n = int.from_bytes(b[12:16], "little"); return json.loads(b[20:20 + n])


def export_glb(coll, path, fmt="WEBP"):
    """Draco + WebP GLB of the asset. Lights export in COMPAT units (W / 4pi, no 683 lm/W): three.js then lights the
    asset at the same scale as its emissive surfaces and the environment, like Cycles does. If the exporter fails to write a packed image (it composes metal/rough maps
    through a temp file and that can fail), fall back to the source format so no texture is left without a source."""
    for o in bpy.context.view_layer.objects: o.select_set(False)
    for o in coll.all_objects: o.select_set(True)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", use_selection=True, export_apply=True,
                              export_yup=True, export_lights=True, export_import_convert_lighting_mode="COMPAT",
                              export_draco_mesh_compression_enable=True, export_draco_mesh_compression_level=7,
                              export_image_format=fmt, export_image_quality=82)
    bad = [t for t in _glb_json(path).get("textures", []) if "source" not in t and not t.get("extensions")]
    if bad and fmt != "AUTO":
        print(f"export: {len(bad)} texture(s) without an image in {fmt}, retrying with AUTO", flush=True)
        return export_glb(coll, path, "AUTO")
    return os.path.getsize(path)


def preview(coll, path, size=640, samples=48, night=True):
    """Studio still: 3/4 from the front-left, dusk HDRI fill, dark floor that catches a reflection. Returns the
    objects it added (remove them before saving the asset .blend)."""
    sc = bpy.context.scene; added = []
    objs = list(coll.all_objects); lo, hi = bbox(objs); c = (lo + hi) / 2; r = (hi - lo).length / 2
    cam_d = bpy.data.cameras.new("PreviewCam"); cam_d.lens = 50; cam = bpy.data.objects.new("PreviewCam", cam_d)
    sc.collection.objects.link(cam); added.append(cam); sc.camera = cam
    fov = 2 * math.atan(18 / 50); dist = r / math.sin(fov / 2) * 1.02
    dirv = Vector((-0.62, -1.0, 0.42)).normalized(); cam.location = c + dirv * dist
    cam.rotation_euler = (-dirv).to_track_quat("-Z", "Y").to_euler()
    cam_d.clip_start = dist * 0.01; cam_d.clip_end = dist * 10
    fl = mat("PreviewFloor", (0.035, 0.037, 0.042), 0.35)
    bm = bmesh.new(); bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=max(4, r * 8))
    me = bpy.data.meshes.new("PreviewFloor"); bm.to_mesh(me); bm.free(); me.materials.append(fl)
    f = bpy.data.objects.new("PreviewFloor", me); f.location = (c.x, c.y, lo.z - 0.001); sc.collection.objects.link(f); added.append(f)
    key = bpy.data.lights.new("PreviewKey", "AREA"); key.energy = 120 * r * r + 20; key.size = r * 1.5; key.color = (0.75, 0.82, 1.0)
    k = bpy.data.objects.new("PreviewKey", key); k.location = c + Vector((1.2, -0.8, 1.6)) * (r * 2.2 + 0.5)
    k.rotation_euler = (c - k.location).to_track_quat("-Z", "Y").to_euler(); sc.collection.objects.link(k); added.append(k)
    W = bpy.data.worlds.new("PreviewWorld"); sc.world = W; N = W.node_tree.nodes; L = W.node_tree.links
    hdr = os.path.join(SRC, "polyhaven", "modern_evening_street_2k.hdr")
    lp = N.new("ShaderNodeLightPath"); mix = N.new("ShaderNodeMixShader"); bgc = N.new("ShaderNodeBackground")
    bgc.inputs["Color"].default_value = (0.012, 0.013, 0.017, 1)
    bg = N["Background"]; bg.inputs["Strength"].default_value = 0.35 if night else 1.0
    if os.path.exists(hdr):
        e = N.new("ShaderNodeTexEnvironment"); e.image = bpy.data.images.load(hdr, check_existing=True); L.new(e.outputs["Color"], bg.inputs["Color"])
    L.new(lp.outputs["Is Camera Ray"], mix.inputs[0]); L.new(bg.outputs[0], mix.inputs[1]); L.new(bgc.outputs[0], mix.inputs[2])
    L.new(mix.outputs[0], N["World Output"].inputs["Surface"])
    render_setup(samples, size, size)
    sc.render.filepath = path; sc.render.image_settings.file_format = "PNG"
    bpy.ops.render.render(write_still=True)
    return added


def render_setup(samples, w, h, bloom=0.3):
    sc = bpy.context.scene; rd = sc.render; rd.engine = "CYCLES"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.compute_device_type = "OPTIX"; prefs.get_devices()
    for dv in prefs.devices: dv.use = dv.type == "OPTIX"
    sc.cycles.device = "GPU"; sc.cycles.samples = samples; sc.cycles.use_denoising = True; sc.cycles.denoiser = "OPTIX"
    sc.cycles.max_bounces = 6; sc.cycles.seed = 1907
    rd.resolution_x, rd.resolution_y, rd.resolution_percentage = w, h, 100
    sc.view_settings.view_transform = "AgX"; sc.view_settings.look = "AgX - Medium High Contrast"
    if bloom and not sc.compositing_node_group:
        comp = bpy.data.node_groups.new("Comp", "CompositorNodeTree")
        comp.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
        rl = comp.nodes.new("CompositorNodeRLayers"); gl = comp.nodes.new("CompositorNodeGlare"); go = comp.nodes.new("NodeGroupOutput")
        gl.inputs["Type"].default_value = "Bloom"; gl.inputs["Quality"].default_value = "High"
        gl.inputs["Threshold"].default_value = 1.0; gl.inputs["Strength"].default_value = bloom; gl.inputs["Size"].default_value = 0.55
        comp.links.new(rl.outputs["Image"], gl.inputs["Image"]); comp.links.new(gl.outputs["Image"], go.inputs[0])
        sc.compositing_node_group = comp; rd.use_compositing = True


def mark_asset(coll, meta, preview_png=None):
    coll.asset_mark(); ad = coll.asset_data
    ad.description = meta.get("about", ""); ad.author = meta.get("author", "Motion Studio")
    try: ad.license = meta.get("license", ""); ad.copyright = meta.get("source", "")
    except Exception: pass
    for t in meta.get("tags", []): ad.tags.new(t, skip_if_exists=True)
    if preview_png and os.path.exists(preview_png):
        try:
            with bpy.context.temp_override(id=coll):
                bpy.ops.ed.lib_id_load_custom_preview(filepath=preview_png)
        except Exception as e:
            print("preview not attached:", e)


def save_blend(path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=path, compress=True)
    bpy.ops.file.make_paths_relative()   # textures resolve from the .blend's folder, so the library can move
    bpy.ops.wm.save_mainfile(compress=True)
