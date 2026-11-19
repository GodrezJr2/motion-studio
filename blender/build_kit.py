# Build a kit into the asset library: per asset a marked Blender asset (.blend), a web GLB (Draco, WebP textures),
# a turntable still and meta.json.
#
#   blender -b --factory-startup -P blender/build_kit.py -- tokyo-street [--only lantern,awning] [--no-preview] [--samples 48]
#
# Output: assets3d/<kit>/<asset>/{<asset>.blend, <asset>.glb, preview.png, meta.json}. `ms assets build <kit>` runs
# this and then writes assets3d/index.json + INDEX.md + the kit contact sheet.
import sys, os, json, time, importlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "kits"))
import bpy
import ms3d

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
def arg(name, default=None):
    return argv[argv.index(name) + 1] if name in argv else default
kit_name = argv[0] if argv and not argv[0].startswith("--") else "tokyo-street"
kit = importlib.import_module(kit_name.replace("-", "_"))
only = set(arg("--only", "").split(",")) - {""}
samples = int(arg("--samples", "48"))
out_root = os.path.join(ms3d.LIB, kit.KIT)

for name, (builder, kind, tags, about) in kit.ASSETS.items():
    if only and name not in only: continue
    t0 = time.time()
    ms3d.reset()
    coll = ms3d.collection(name)
    builder()
    root = ms3d.finalize(coll, name, cast_shadow=name != "lantern")
    d = os.path.join(out_root, name); os.makedirs(d, exist_ok=True)
    lo, hi = ms3d.bbox([root])
    glb = os.path.join(d, name + ".glb")
    size = ms3d.export_glb(coll, glb)
    prev = os.path.join(d, "preview.png")
    if "--no-preview" not in argv:
        added = ms3d.preview(coll, prev, samples=samples)
        for o in added: bpy.data.objects.remove(o)
    src = kit.SOURCES.get(name)
    meta = {
        "name": name, "kit": kit.KIT, "id": f"{kit.KIT}/{name}", "kind": kind, "tags": tags, "about": about,
        "dims_m": [round(hi.x - lo.x, 3), round(hi.y - lo.y, 3), round(hi.z - lo.z, 3)],
        "bounds_m": [[round(v, 3) for v in lo], [round(v, 3) for v in hi]],
        "tris": ms3d.tris(root), "materials": len(root.data.materials),
        "lights": [{"type": o.data.type, "w": o.data.energy, "at": [round(v, 3) for v in o.matrix_world.translation]}
                   for o in coll.objects if o.type == "LIGHT"],
        "glb_bytes": size,
        "license": "CC0 1.0 (Poly Haven model)" if src else "CC0 1.0 (built here; textures from Poly Haven, CC0)",
        "source": f"https://polyhaven.com/a/{src}" if src else "blender/kits/" + kit.__name__ + ".py",
        "textures_from": [f"https://polyhaven.com/a/{t}" for t in kit.PH_TEX.get(name, [])],
        "pivot": kit.PIVOT[kind], "up": "Blender +Z / glTF +Y", "front": "Blender -Y / glTF +Z",
        "anchors": getattr(kit, "ANCHORS", {}).get(name),
        "files": {"blend": name + ".blend", "glb": name + ".glb", "preview": "preview.png"},
        "built": time.strftime("%Y-%m-%d %H:%M"),
    }
    ms3d.mark_asset(coll, {**meta, "author": "Motion Studio"}, prev)
    ms3d.save_blend(os.path.join(d, name + ".blend"))
    json.dump(meta, open(os.path.join(d, "meta.json"), "w", encoding="utf8"), indent=1, ensure_ascii=False)
    print(f"ASSET {name} tris={meta['tris']} glb={size / 1024:.0f}KB {time.time() - t0:.1f}s", flush=True)
print("done", out_root)
