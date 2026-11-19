# Kit "tokyo-street": a dusk Tokyo backstreet, modular. Each builder makes one asset in the current collection at the
# kit convention (Z up, metres, pivot centre-bottom-front, front faces -Y, the building side is +Y).
# Floor modules are 4.0 m wide and stack: ground (3.0 m) + floors (2.8 m each) + parapet. Attachments (signs, lanterns,
# awnings) hang off a wall at y = 0 toward -Y.
import math, random
import numpy as np
from ms3d import *

KIT = "tokyo-street"
W = 4.0            # module width
GROUND_H, FLOOR_H = 3.0, 2.8


# ---------------------------------------------------------------- shared materials
def M():
    """Kit materials, made once per build (ms3d.mat caches by name)."""
    return dict(
        plaster=mat_tex("plaster", tex_set("grey_plaster_02", "plaster", tint=(0.72, 0.69, 0.64), rough=(0.65, 0.95))),
        plaster_dk=mat_tex("plaster_dark", tex_set("grey_plaster_02", "plaster_dark", tint=(0.36, 0.37, 0.4), rough=(0.6, 0.95))),
        conc=mat_tex("concrete", tex_set("concrete_wall_008", "concrete", tint=(0.55, 0.55, 0.57), rough=(0.4, 0.85))),
        corr=mat_tex("corrugated", tex_set("corrugated_iron", "corrugated", tint=(0.45, 0.52, 0.55), rough=(0.35, 0.8)), metal=0.6),
        shutter=mat_tex("shutter", tex_set("painted_metal_shutter", "shutter", tint=(0.62, 0.66, 0.7), rough=(0.3, 0.7)), metal=0.3),
        cedar=mat_tex("cedar", tex_set("japanese_cedar_planks", "cedar", tint=(0.5, 0.36, 0.26), rough=(0.45, 0.8))),
        wood=mat_tex("wood_worn", tex_set("wood_table_worn", "wood_worn", tint=(0.7, 0.55, 0.4), rough=(0.4, 0.75))),
        alu=mat("aluminium", (0.55, 0.56, 0.58), 0.35, 1.0),
        steel_dk=mat("steel_dark", (0.06, 0.065, 0.07), 0.45, 0.8),
        black=mat("black", (0.015, 0.015, 0.017), 0.6),
        rubber=mat("rubber", (0.02, 0.02, 0.02), 0.8),
        pvc=mat("pvc_grey", (0.55, 0.56, 0.55), 0.45),
        ac=mat("ac_white", (0.74, 0.74, 0.71), 0.45),
        glass=mat("glass", (0.02, 0.025, 0.03), 0.04, alpha=0.22),
        glass_dark=mat("glass_dark", (0.01, 0.012, 0.016), 0.05, coat=0.0),
        frosted=mat("glass_frosted", (0.5, 0.55, 0.58), 0.55, alpha=0.85),
        room_dark=mat("room_dark", (0.03, 0.028, 0.026), 0.8),
        cable=mat("cable", (0.012, 0.012, 0.012), 0.5),
    )


def window(m, x0, x1, z0, z1, depth=0.3, recess=0.17, lit=None, bars=False, frosted=False, rnd=None):
    """A window hole x0..x1, z0..z1 in a wall of `depth`: aluminium frame set back `recess`, sliding sashes, sill,
    and a room behind (dark, or a warm-lit curtain when lit is a colour)."""
    y = recess
    cbox("frame_b", ((x0 + x1) / 2, y, z0 + 0.02), (x1 - x0, 0.07, 0.04), m["alu"])
    cbox("frame_t", ((x0 + x1) / 2, y, z1 - 0.02), (x1 - x0, 0.07, 0.04), m["alu"])
    cbox("frame_l", (x0 + 0.02, y, (z0 + z1) / 2), (0.04, 0.07, z1 - z0), m["alu"])
    cbox("frame_r", (x1 - 0.02, y, (z0 + z1) / 2), (0.04, 0.07, z1 - z0), m["alu"])
    xm = (x0 + x1) / 2
    cbox("sash", (xm, y - 0.01, (z0 + z1) / 2), (0.035, 0.03, z1 - z0 - 0.06), m["alu"])  # meeting rail
    g = m["frosted"] if frosted else m["glass"]
    cbox("pane1", ((x0 + xm) / 2, y + 0.012, (z0 + z1) / 2), (xm - x0 - 0.05, 0.006, z1 - z0 - 0.06), g)
    cbox("pane2", ((xm + x1) / 2, y - 0.012, (z0 + z1) / 2), (x1 - xm - 0.05, 0.006, z1 - z0 - 0.06), g)
    # sill: a pressed metal drip under the window
    box("sill", (x0 - 0.04, -0.07, z0 - 0.05), (x1 + 0.04, recess - 0.02, z0), m["alu"])
    # the room: back wall and floor/ceiling reveal so the window has depth when you pass it
    rx0, rx1 = max(-W / 2 + 0.02, x0 - 0.3), min(W / 2 - 0.02, x1 + 0.3)
    box("room_back", (rx0, depth + 0.9, z0 - 0.6), (rx1, depth + 0.92, z1 + 0.4), m["room_dark"])
    box("room_floor", (rx0, depth, z0 - 0.62), (rx1, depth + 0.92, z0 - 0.6), m["room_dark"])
    if lit:
        cur = mat(f"curtain_{lit[0]:.2f}", (0.5, 0.42, 0.32), 0.9, emit=lit, strength=0.9)
        cw = (x1 - x0) * (rnd.uniform(0.35, 0.6) if rnd else 0.5)
        box("curtain", (x1 - cw, y + 0.08, z0 + 0.03), (x1 - 0.05, y + 0.1, z1 - 0.04), cur)
        box("room_glow", (rx0, depth + 0.88, z0 - 0.6), (rx1, depth + 0.89, z1 + 0.4),
            mat(f"room_glow_{lit[0]:.2f}", (0.2, 0.15, 0.1), 0.9, emit=lit, strength=0.6))
    else:
        cur = mat("curtain_off", (0.42, 0.4, 0.36), 0.9)
        box("curtain", (x0 + 0.05, y + 0.08, z0 + 0.03), (x0 + (x1 - x0) * 0.4, y + 0.1, z1 - 0.04), cur)
    if bars:  # Japanese window grille
        n = int((x1 - x0) / 0.11)
        for k in range(n + 1):
            xx = x0 + 0.03 + k * (x1 - x0 - 0.06) / n
            cbox("bar", (xx, -0.05, (z0 + z1) / 2), (0.016, 0.016, z1 - z0 + 0.06), m["alu"])
        for zz in (z0 + 0.06, z1 - 0.06):
            cbox("barh", ((x0 + x1) / 2, -0.05, zz), (x1 - x0 + 0.06, 0.02, 0.025), m["alu"])
        for xx in (x0 - 0.03, x1 + 0.03):
            cbox("barbr", (xx, -0.03, (z0 + z1) / 2), (0.03, 0.06, z1 - z0 + 0.06), m["alu"])


def wall_with_holes(m, wallmat, h, holes, depth=0.3, tile=2.0):
    """A wall slab W x h x depth (front at y=0) with rectangular holes [(x0, x1, z0, z1)], built from strips so every
    hole has real reveals."""
    xs = sorted({-W / 2, W / 2, *[v for hh in holes for v in hh[:2]]})
    for a, b in zip(xs, xs[1:]):
        xm = (a + b) / 2
        spans = sorted([hh for hh in holes if hh[0] <= xm <= hh[1]], key=lambda hh: hh[2])
        z = 0.0
        for hh in spans:
            if hh[2] > z: box("wall", (a, 0, z), (b, depth, hh[2]), wallmat, tile=tile)
            z = hh[3]
        if z < h: box("wall", (a, 0, z), (b, depth, h), wallmat, tile=tile)


def ac_unit(m, cx, cz, y_front=-0.32, w=0.78, h=0.56, rnd=None):
    """Outdoor AC unit on wall brackets: casing, fan grille, side fins, refrigerant pipes into the wall."""
    d = abs(y_front)
    box("ac_case", (cx - w / 2, y_front, cz - h / 2), (cx + w / 2, -0.03, cz + h / 2), m["ac"], bevel=0.012)
    fx = cx - w * 0.12
    cyl("ac_fan_recess", (fx, y_front - 0.002, cz), (fx, y_front + 0.03, cz), h * 0.38, m["black"], seg=32, smooth=False)
    for k in range(6):  # grille rings
        cyl("ac_grille", (fx, y_front - 0.006, cz - h * 0.36 + k * h * 0.144), (fx, y_front - 0.006, cz - h * 0.36 + k * h * 0.144 + 0.006),
            0.004, m["ac"], seg=6)
    for k in range(7):
        zz = cz - h * 0.36 + k * h * 0.12
        cbox("ac_bar", (fx, y_front - 0.008, zz), (h * 0.74, 0.006, 0.006), m["ac"])
    for k in range(5):  # fins on the side
        cbox("ac_fin", (cx + w * 0.34, y_front - 0.004, cz - h * 0.3 + k * h * 0.15), (w * 0.2, 0.006, 0.012), m["pvc"])
    for sx in (-1, 1):  # brackets
        box("ac_brk", (cx + sx * w * 0.35 - 0.02, y_front - 0.02, cz - h / 2 - 0.04), (cx + sx * w * 0.35 + 0.02, 0, cz - h / 2), m["steel_dk"])
        box("ac_brk2", (cx + sx * w * 0.35 - 0.015, -0.06, cz - h / 2 - 0.3), (cx + sx * w * 0.35 + 0.015, 0, cz - h / 2), m["steel_dk"])
    # insulated pipes: out of the side, up and into the wall
    px = cx + w / 2 + 0.06
    tube("ac_pipe", [(cx + w / 2 - 0.05, y_front * 0.5, cz - h * 0.2), (px, y_front * 0.5, cz - h * 0.2), (px, -0.05, cz),
                     (px, -0.05, cz + h * 0.9), (px, 0.05, cz + h * 0.9)], 0.022, m["ac"])


def drain_pipe(m, x, h, y=-0.07):
    cyl("pipe", (x, y, 0), (x, y, h), 0.045, m["pvc"], seg=16)
    for z in (0.4, h - 0.4):
        box("clamp", (x - 0.055, y - 0.02, z - 0.02), (x + 0.055, 0, z + 0.02), m["steel_dk"])


def cables(m, z, n=4, y=-0.04, seed=1, span=W):
    rnd = random.Random(seed)
    for k in range(n):
        zz = z + k * 0.035; s = rnd.uniform(0.05, 0.16)
        tube("cable", sag((-span / 2, y - k * 0.012, zz), (span / 2, y - k * 0.012, zz), s, 12), 0.008 + 0.003 * (k % 2), m["cable"])
    for xx in (-span / 2 + 0.2, span / 2 - 0.2):  # stand-off hooks
        cbox("hook", (xx, y / 2, z + 0.05), (0.03, abs(y) + 0.03, 0.03), m["steel_dk"])


# ---------------------------------------------------------------- floor modules (4.0 x 2.8 m)
def facade_plaster(variant=0):
    m = M(); rnd = random.Random(11 + variant); h = FLOOR_H
    holes = [(-1.65, -0.35, 0.85, 2.2), (0.35, 1.65, 0.85, 2.2)]
    wall_with_holes(m, m["plaster"], h, holes)
    window(m, *holes[0], lit=(1.0, 0.6, 0.32), rnd=rnd)
    window(m, *holes[1], bars=True, rnd=rnd)
    box("band", (-W / 2, -0.04, h - 0.12), (W / 2, 0, h), m["conc"], tile=1.5)  # floor-line band
    ac_unit(m, 1.0, 0.42)
    drain_pipe(m, 1.86, h)
    cables(m, h - 0.34, 3, seed=variant)
    cbox("meter", (-1.85, -0.05, 0.5), (0.18, 0.1, 0.26), m["pvc"], bevel=0.01)


def facade_balcony(variant=0):
    m = M(); rnd = random.Random(21 + variant); h = FLOOR_H
    hole = (-1.45, 1.45, 0.18, 2.25)
    wall_with_holes(m, m["plaster_dk"], h, [hole])
    window(m, *hole, recess=0.2, lit=(1.0, 0.72, 0.45), rnd=rnd)
    # balcony: slab, drip edge, steel railing with fine pickets, a laundry pole with a towel, AC unit on the floor
    box("slab", (-W / 2, -0.95, 0), (W / 2, 0.02, 0.14), m["conc"], tile=1.5)
    box("slab_edge", (-W / 2, -0.97, -0.03), (W / 2, -0.93, 0.16), m["conc"], tile=1.5)
    z_r = 1.08
    box("rail_top", (-W / 2 + 0.05, -0.95, z_r), (W / 2 - 0.05, -0.89, z_r + 0.05), m["alu"])
    box("rail_bot", (-W / 2 + 0.05, -0.94, 0.22), (W / 2 - 0.05, -0.9, 0.25), m["alu"])
    n = 34
    for k in range(n + 1):
        x = -W / 2 + 0.08 + k * (W - 0.16) / n
        cbox("picket", (x, -0.92, (0.25 + z_r) / 2), (0.018, 0.018, z_r - 0.25), m["alu"])
    for sx in (-1, 1):
        box("rail_side", (sx * (W / 2 - 0.05) - 0.025, -0.95, 0.14), (sx * (W / 2 - 0.05) + 0.025, -0.02, z_r + 0.05), m["alu"])
    # privacy panel between balconies
    box("divider", (W / 2 - 0.04, -0.93, 0.14), (W / 2, 0, 2.0), m["frosted"])
    cyl("laundry_pole", (-1.6, -0.6, 1.9), (1.4, -0.6, 1.9), 0.015, m["alu"], seg=8)
    for x0, w_, col in ((-1.2, 0.36, (0.75, 0.32, 0.25)), (-0.6, 0.5, (0.72, 0.74, 0.76)), (0.4, 0.3, (0.25, 0.32, 0.5))):
        box("towel", (x0, -0.61, 1.25 + rnd.uniform(0, 0.15)), (x0 + w_, -0.596, 1.9), mat(f"cloth_{col[0]}", col, 0.95))
    ac_unit(m, 1.25, 0.47, y_front=-0.62, w=0.72, h=0.52)
    drain_pipe(m, -1.86, h, y=-0.07)
    cables(m, h - 0.3, 2, seed=5 + variant)


def facade_siding(variant=0):
    m = M(); rnd = random.Random(31 + variant); h = FLOOR_H
    hole = (-1.3, 0.9, 1.0, 2.1)
    wall_with_holes(m, m["corr"], h, [hole], tile=1.6)
    window(m, *hole, bars=True, frosted=True, lit=(0.85, 0.92, 1.0), rnd=rnd)
    for x0 in (-W / 2, W / 2 - 0.08):  # corner trims
        box("trim", (x0, -0.03, 0), (x0 + 0.08, 0.02, h), m["steel_dk"])
    # electric/gas meters with conduits, a cable bundle running diagonally to a junction box
    for i, xx in enumerate((1.35, 1.65)):
        box("meter_box", (xx - 0.11, -0.12, 1.0), (xx + 0.11, 0, 1.36), m["pvc"], bevel=0.01)
        cbox("meter_face", (xx, -0.125, 1.22), (0.12, 0.01, 0.1), mat("meter_glass", (0.3, 0.32, 0.3), 0.1))
        cyl("conduit", (xx, -0.06, 1.36), (xx, -0.06, h), 0.018, m["pvc"], seg=8)
    box("jbox", (1.25, -0.14, 2.2), (1.75, 0, 2.5), m["pvc"], bevel=0.01)
    for k in range(5):
        a = (-W / 2, -0.06 - k * 0.012, 2.55 + k * 0.03); b = (1.25, -0.08 - k * 0.012, 2.35 + k * 0.02)
        tube("bundle", sag(a, b, 0.06 + 0.02 * k, 12), 0.007, m["cable"])
    tube("bundle_down", [(1.5, -0.08, 2.2), (1.5, -0.09, 1.6), (1.5, -0.12, 1.37)], 0.012, m["cable"])
    box("band", (-W / 2, -0.05, h - 0.1), (W / 2, 0, h), m["steel_dk"])
    ac_unit(m, -0.4, 0.45, w=0.7, h=0.5)


# ---------------------------------------------------------------- ground floor modules (4.0 x 3.0 m)
def noren_tex():
    def f(u, v):
        c = np.zeros(u.shape + (3,), np.float32); c[...] = (0.03, 0.05, 0.12)       # indigo
        edge = (v < 0.06) | (v > 0.96)
        c[edge] = (0.02, 0.03, 0.07)
        return c
    return gen_tex("noren_indigo", f, 256)


def shopfront_kissa(variant=0):
    """A small kissaten front: cedar fascia with lit letters, a big window onto a warm room with shelves, counter and a
    pendant lamp, a door with a noren curtain carrying 喫茶."""
    m = M(); rnd = random.Random(41 + variant); h = GROUND_H; D = 2.2
    warm = (1.0, 0.62, 0.34)
    # structure: pillars, fascia, stall riser under the window
    box("pillar_l", (-W / 2, -0.06, 0), (-W / 2 + 0.22, 0.25, h), m["cedar"], tile=1.2)
    box("pillar_r", (W / 2 - 0.22, -0.06, 0), (W / 2, 0.25, h), m["cedar"], tile=1.2)
    box("pillar_m", (0.55, -0.04, 0), (0.7, 0.25, 2.35), m["cedar"], tile=1.2)
    box("fascia", (-W / 2, -0.12, 2.35), (W / 2, 0.25, h), m["cedar"], tile=1.2)
    box("fascia_lip", (-W / 2, -0.16, 2.33), (W / 2, -0.1, 2.39), m["steel_dk"])
    box("riser", (-W / 2 + 0.22, -0.02, 0), (0.55, 0.25, 0.55), m["conc"], tile=1.2)
    box("w_frame_b", (-W / 2 + 0.22, -0.03, 0.55), (0.55, 0.1, 0.6), m["steel_dk"])
    box("w_frame_t", (-W / 2 + 0.22, -0.03, 2.3), (0.55, 0.1, 2.35), m["steel_dk"])
    box("w_mull", (-0.68, -0.03, 0.6), (-0.64, 0.1, 2.3), m["steel_dk"])
    box("shop_glass", (-W / 2 + 0.22, 0.04, 0.6), (0.55, 0.05, 2.3), m["glass"])
    # lit letters on the fascia (exposure-safe: warm, strength 1.6, a dark back plate keeps the glyph edges)
    letter = mat("letter_lit", (1.0, 0.9, 0.75), 0.4, emit=(1.0, 0.85, 0.62), strength=1.6)
    text("fascia_text", "珈琲 ひかり", (-0.7, -0.125, 2.67), 0.36, letter, extrude=0.02)
    # door + noren
    box("door_frame", (0.7, -0.02, 2.2), (W / 2 - 0.22, 0.1, 2.35), m["steel_dk"])
    box("door_glass", (0.75, 0.12, 0.0), (W / 2 - 0.27, 0.13, 2.2), mat("door_glass", (0.06, 0.05, 0.04), 0.1, emit=warm, strength=0.25))
    nm = mat("noren", (1, 1, 1), 0.95, base_tex=noren_tex())
    ink = mat("noren_ink", (0.92, 0.9, 0.85), 0.9)
    pole = cyl("noren_pole", (0.68, -0.14, 2.28), (W / 2 - 0.2, -0.14, 2.28), 0.015, m["wood"], seg=8)
    x0, x1 = 0.78, W / 2 - 0.3; npan = 3; gap = 0.03; pw = (x1 - x0 - gap * (npan - 1)) / npan
    for k in range(npan):
        a = x0 + k * (pw + gap)
        box("noren_panel", (a, -0.135, 1.55), (a + pw, -0.125, 2.27), nm, tile=1.0)
    text("noren_text", "喫茶", ((x0 + x1) / 2, -0.141, 1.88), 0.3, ink, extrude=0.001)
    # interior: floor, walls, ceiling, a glowing ceiling panel, a light
    box("in_floor", (-W / 2 + 0.2, 0.25, -0.02), (W / 2 - 0.2, D, 0.0), m["wood"], tile=1.0)
    box("in_back", (-W / 2 + 0.2, D, 0), (W / 2 - 0.2, D + 0.05, h), mat("in_wall", (0.62, 0.5, 0.38), 0.85))
    box("in_left", (-W / 2 + 0.17, 0.25, 0), (-W / 2 + 0.22, D, h), mat("in_wall", (0.62, 0.5, 0.38), 0.85))
    box("in_right", (W / 2 - 0.22, 0.25, 0), (W / 2 - 0.17, D, h), mat("in_wall", (0.62, 0.5, 0.38), 0.85))
    box("in_ceil", (-W / 2 + 0.2, 0.25, 2.6), (W / 2 - 0.2, D, 2.62), m["room_dark"])
    box("in_lamp", (-1.2, 0.8, 2.58), (0.2, 1.6, 2.6), mat("ceiling_lamp", (1, 0.95, 0.85), 0.5, emit=(1.0, 0.82, 0.6), strength=3.0))
    light("shop_light", "POINT", (-0.6, 1.1, 2.1), 60, warm, 0.4)
    # shelves along the back wall with jars, tins and cups (seeded)
    for s in range(4):
        z = 0.95 + s * 0.38
        box("shelf", (-1.75, D - 0.32, z), (0.5, D, z + 0.025), m["wood"])
        x = -1.7
        while x < 0.4:
            kind = rnd.random(); col = rnd.choice([(0.55, 0.12, 0.08), (0.12, 0.25, 0.18), (0.8, 0.7, 0.45), (0.2, 0.15, 0.1), (0.85, 0.83, 0.78)])
            w_ = rnd.uniform(0.07, 0.13); hh = rnd.uniform(0.12, 0.28)
            if kind < 0.5:
                cyl("jar", (x + w_ / 2, D - 0.16, z + 0.025), (x + w_ / 2, D - 0.16, z + 0.025 + hh), w_ / 2, mat(f"tin_{col[0]}", col, 0.35, 0.5), seg=12)
            else:
                box("box", (x, D - 0.26, z + 0.025), (x + w_, D - 0.08, z + 0.025 + hh), mat(f"pack_{col[0]}", col, 0.6))
            x += w_ + rnd.uniform(0.01, 0.05)
    # counter with a coffee machine and a pendant lamp over it
    box("counter", (-1.5, 1.2, 0), (0.45, 1.6, 1.0), m["cedar"], tile=1.0)
    box("counter_top", (-1.55, 1.15, 1.0), (0.5, 1.65, 1.04), m["wood"])
    box("machine", (-0.4, 1.3, 1.04), (-0.05, 1.55, 1.4), m["alu"], bevel=0.01)
    cyl("cup1", (-1.1, 1.3, 1.04), (-1.1, 1.3, 1.12), 0.04, mat("cup", (0.9, 0.88, 0.84), 0.15), seg=16)
    cyl("pend_cord", (-0.9, 1.0, 2.6), (-0.9, 1.0, 1.95), 0.004, m["black"], seg=6)
    sphere("pend_bulb", (-0.9, 1.0, 1.88), 0.09, mat("pendant", (1, 0.9, 0.7), 0.3, emit=(1.0, 0.75, 0.45), strength=4.0))
    for i in range(2):  # stools at the counter
        x = -1.2 + i * 0.8
        cyl("stool_leg", (x, 0.95, 0), (x, 0.95, 0.68), 0.025, m["steel_dk"], seg=8)
        cyl("stool_seat", (x, 0.95, 0.68), (x, 0.95, 0.73), 0.17, mat("seat_red", (0.4, 0.05, 0.04), 0.5), seg=20)
    # a menu stand board outside the door
    box("menu_board", (1.2, -0.62, 0.0), (1.7, -0.58, 0.85), m["black"])
    text("menu_text", "本日の珈琲", (1.45, -0.625, 0.62), 0.07, mat("chalk", (0.9, 0.9, 0.86), 0.9), extrude=0.0005)


def shutter_front(variant=0):
    """A closed shop: roller shutter in its box, side rails, a concrete frame and a small side door."""
    m = M(); h = GROUND_H
    box("frame_l", (-W / 2, -0.05, 0), (-W / 2 + 0.25, 0.3, h), m["conc"], tile=1.5)
    box("frame_r", (W / 2 - 0.25, -0.05, 0), (W / 2, 0.3, h), m["conc"], tile=1.5)
    box("lintel", (-W / 2, -0.05, 2.6), (W / 2, 0.3, h), m["conc"], tile=1.5)
    box("shutter_box", (-W / 2 + 0.25, -0.18, 2.32), (0.95, 0.1, 2.6), m["steel_dk"], bevel=0.01)
    box("shutter", (-W / 2 + 0.28, 0.0, 0.02), (0.92, 0.03, 2.32), m["shutter"], tile=1.4)
    box("shutter_foot", (-W / 2 + 0.28, -0.025, 0.0), (0.92, 0.04, 0.06), m["steel_dk"])
    for x in (-W / 2 + 0.25, 0.92):
        box("rail", (x, -0.04, 0), (x + 0.04, 0.05, 2.32), m["alu"])
    box("pillar", (0.95, -0.03, 0), (1.15, 0.3, 2.6), m["conc"], tile=1.5)
    box("door", (1.2, 0.08, 0), (W / 2 - 0.3, 0.12, 2.15), mat("door_green", (0.12, 0.2, 0.16), 0.5, 0.4))
    cbox("knob", (1.35, 0.06, 1.0), (0.03, 0.05, 0.12), m["alu"])
    box("door_frame", (1.15, -0.02, 2.15), (W / 2 - 0.25, 0.3, 2.6), m["conc"], tile=1.5)
    box("vent", (1.4, 0.05, 2.25), (1.9, 0.07, 2.45), m["alu"])
    for k in range(5): cbox("vent_slat", (1.65, 0.04, 2.27 + k * 0.04), (0.48, 0.02, 0.012), m["steel_dk"])
    # a paper notice taped to the shutter
    box("notice", (-0.6, -0.002, 1.2), (-0.2, 0.0, 1.6), mat("paper", (0.82, 0.8, 0.74), 0.9))
    text("notice_text", "本日休業", (-0.4, -0.004, 1.45), 0.075, mat("ink_black", (0.03, 0.03, 0.03), 0.8), extrude=0.0003)


def parapet(variant=0):
    """Roof cap for a module stack: parapet wall, coping, a rooftop rail and a water tank on one end."""
    m = M()
    box("parapet", (-W / 2, 0, 0), (W / 2, 0.25, 0.7), m["conc"], tile=1.5)
    box("coping", (-W / 2, -0.06, 0.7), (W / 2, 0.3, 0.78), m["alu"])
    for x in np.linspace(-W / 2 + 0.1, W / 2 - 0.1, 8):
        cyl("rail_post", (x, 0.6, 0.78), (x, 0.6, 1.8), 0.02, m["alu"], seg=8)
    cyl("rail", (-W / 2 + 0.1, 0.6, 1.78), (W / 2 - 0.1, 0.6, 1.78), 0.025, m["alu"], seg=8)
    cyl("tank", (1.0, 1.6, 0.4), (1.0, 1.6, 1.9), 0.55, mat("tank", (0.55, 0.6, 0.62), 0.4), seg=24)
    for a in range(4):
        ang = a * math.pi / 2 + 0.4
        cyl("tank_leg", (1.0 + 0.5 * math.cos(ang), 1.6 + 0.5 * math.sin(ang), 0), (1.0 + 0.5 * math.cos(ang), 1.6 + 0.5 * math.sin(ang), 0.4), 0.03, m["steel_dk"], seg=6)
    box("roof", (-W / 2, 0.25, 0), (W / 2, 3.0, 0.02), m["conc"], tile=1.5)


# ---------------------------------------------------------------- attachments and street furniture
def awning_tex():
    def f(u, v):
        s = (np.floor(u * 10) % 2)[..., None]
        return (1 - s) * np.array([0.5, 0.06, 0.05], np.float32) + s * np.array([0.82, 0.78, 0.7], np.float32)
    return gen_tex("awning_stripe", f, 512)


def awning(variant=0):
    """Canvas shop awning, 3.6 m wide: steel arms, sloped striped canvas with a scalloped valance."""
    m = M(); w = 3.6; depth = 0.9; z0 = 0.0; drop = 0.35
    cm = mat("canvas", (1, 1, 1), 0.85, base_tex=awning_tex())
    # canvas as a thin slab, bent at the front lip: a mesh grid so it sags a little between arms
    bm = bmesh.new(); nx, ny = 24, 8
    verts = []
    for j in range(ny + 1):
        row = []
        for i in range(nx + 1):
            x = -w / 2 + w * i / nx; t = j / ny
            arms = abs(math.sin(math.pi * (i / nx) * 3))      # sag between the 4 arms
            y = -depth * t; z = z0 - drop * t - 0.035 * arms * math.sin(math.pi * t)
            row.append(bm.verts.new((x, y, z)))
        verts.append(row)
    uvl = bm.loops.layers.uv.verify()
    for j in range(ny):
        for i in range(nx):
            f = bm.faces.new((verts[j][i], verts[j][i + 1], verts[j + 1][i + 1], verts[j + 1][i])); f.smooth = True
            for l, (a, b) in zip(f.loops, ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))): l[uvl].uv = (a / nx, b / ny)
    bm.normal_update()
    o = mesh_obj("canvas", bm, cm, uv=False)
    s = o.modifiers.new("solid", "SOLIDIFY"); s.thickness = 0.012
    # valance: scalloped strip hanging at the front
    bm = bmesh.new(); n = 48; vh = 0.2; uv2 = bm.loops.layers.uv.verify()
    top = [bm.verts.new((-w / 2 + w * i / n, -depth, z0 - drop)) for i in range(n + 1)]
    bot = [bm.verts.new((-w / 2 + w * i / n, -depth - 0.005, z0 - drop - vh + 0.05 * abs(math.sin(math.pi * i / 4)))) for i in range(n + 1)]
    for i in range(n):
        f = bm.faces.new((top[i], bot[i], bot[i + 1], top[i + 1]))
        for l, (a, b) in zip(f.loops, ((i, 1), (i, 0), (i + 1, 0), (i + 1, 1))): l[uv2].uv = (a / n, b * 0.1)
    v = mesh_obj("valance", bm, cm, uv=False); v.modifiers.new("solid", "SOLIDIFY").thickness = 0.01
    for x in (-w / 2 + 0.05, -w / 6, w / 6, w / 2 - 0.05):  # arms
        cyl("arm", (x, 0, z0 - 0.55), (x, -depth + 0.02, z0 - drop + 0.02), 0.014, m["steel_dk"], seg=8)
        cbox("arm_plate", (x, -0.01, z0 - 0.55), (0.06, 0.02, 0.1), m["steel_dk"])
    box("head_bar", (-w / 2, -0.05, z0 - 0.03), (w / 2, 0, z0 + 0.03), m["steel_dk"])


def lantern_tex():
    """Chochin paper: red with darker bamboo rib lines and a lighter centre band (emission = this colour)."""
    def f(u, v):
        rib = np.abs(np.cos(v * math.pi * 14))            # dark bamboo ribs, wide enough to survive bloom
        line = 1 - 0.88 * np.clip(1 - (1 - rib) * 4.5, 0, 1)
        lit = 0.55 + 0.45 * np.sin(v * math.pi) ** 1.5    # hotter in the middle, dimmer toward the caps
        c = np.stack([0.95 * lit, 0.16 * lit + 0.03, 0.05 * lit], -1)
        return c * line[..., None]
    return gen_tex("chochin_paper_v2", f, 512)


def lantern(variant=0):
    """Red paper lantern (chochin), 0.55 m: emissive paper (strength 2.5), black caps, hanging wire, a point light
    inside (exported as a glTF punctual light). Pivot: the hook at the top (z = 0), it hangs down."""
    m = M(); r, h = 0.21, 0.55; zc = -0.32 - h / 2
    paper = mat("chochin", (0.6, 0.06, 0.03), 0.75, emit=(1, 1, 1), strength=1.1, emit_tex=lantern_tex(), base_tex=lantern_tex())
    bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=40, v_segments=24, radius=1, calc_uvs=True)
    for v_ in bm.verts:  # fuller than a sphere, with flattened ends where the caps sit
        zz = v_.co.z; rxy = math.hypot(v_.co.x, v_.co.y); k = r * max(0.0, 1 - zz * zz) ** 0.42 / rxy if rxy > 1e-6 else 0
        v_.co = Vector((v_.co.x * k, v_.co.y * k, zc + zz * h / 2))
    for f in bm.faces: f.smooth = True
    mesh_obj("paper", bm, paper, uv=False)
    for dz in (h / 2 - 0.03, -h / 2 + 0.03):
        cyl("cap", (0, 0, zc + dz - 0.03), (0, 0, zc + dz + 0.03), r * 0.55, m["black"], seg=24)
    cyl("wire", (0, 0, zc + h / 2 + 0.03), (0, 0, 0), 0.004, m["steel_dk"], seg=6)
    cbox("hook", (0, 0, -0.01), (0.04, 0.01, 0.02), m["steel_dk"])
    tube("tassel", [(0, 0, zc - h / 2 - 0.03), (0, 0, zc - h / 2 - 0.12)], 0.006, mat("tassel", (0.9, 0.7, 0.2), 0.6))
    light("lantern_light", "POINT", (0, 0, zc), 18, (1.0, 0.36, 0.12), r * 0.8)


def _sign(text_body, panel_col, ink_col, strength, tall=None, name="sign"):
    """Blade sign (tategaki light box): sticks out from the wall along -Y, both faces (+-X) carry real glyphs.
    Exposure-safe: the panel emits at `strength` <= 1.6 and the ink is a non-emissive layer on top, so glyphs survive
    tone mapping and bloom. Pivot: the wall bracket (y = 0), z = 0 at the bottom of the box."""
    m = M(); n = len(text_body); hh = tall or (0.34 * n + 0.24); y0, y1 = -0.28, -0.8; t = 0.16
    cy = (y0 + y1) / 2
    face = mat(f"sign_face_{name}", panel_col, 0.4, emit=panel_col, strength=strength)
    ink = mat(f"sign_ink_{name}", ink_col, 0.5)
    box("frame", (-t / 2, y1 - 0.02, -0.02), (t / 2, y0 + 0.02, hh + 0.02), m["steel_dk"], bevel=0.008)
    for sx in (-1, 1):
        xa, xb = sorted((sx * t / 2, sx * (t / 2 + 0.004)))
        box("face", (xa, y1 + 0.02, 0.02), (xb, y0 - 0.02, hh - 0.02), face)
        text("glyphs", text_body, (sx * (t / 2 + 0.008), cy, hh / 2), 0.36, ink, rot=(math.pi / 2, 0, sx * math.pi / 2), extrude=0.002, vertical=True)
    for z in (0.12, hh - 0.12):
        box("arm", (-0.02, y0, z - 0.02), (0.02, 0.0, z + 0.02), m["steel_dk"])
    box("plate", (-0.08, -0.01, 0.0), (0.08, 0.0, hh), m["steel_dk"])
    box("cap", (-t / 2 - 0.01, y1 - 0.03, hh + 0.02), (t / 2 + 0.01, y0 + 0.03, hh + 0.06), m["steel_dk"])


def sign_izakaya(v=0): _sign("居酒屋", (0.98, 0.95, 0.88), (0.6, 0.03, 0.02), 1.3, name="izakaya")
def sign_ramen(v=0): _sign("らーめん", (1.0, 0.8, 0.22), (0.08, 0.04, 0.02), 1.2, name="ramen")
def sign_kissa(v=0): _sign("喫茶", (0.98, 0.93, 0.82), (0.25, 0.1, 0.04), 1.3, tall=1.1, name="kissa")
def sign_snack(v=0): _sign("スナック", (0.95, 0.42, 0.62), (1.0, 1.0, 1.0), 0.9, name="snack")


def vending_machine(variant=0):
    """Japanese drink vending machine 1.0 x 0.72 x 1.83 m: lit display of 3 rows of cans behind glass, price buttons,
    coin and bill slots, the take-out flap, a lit header."""
    m = M(); rnd = random.Random(51 + variant); w, d, h = 1.0, 0.72, 1.83
    body = mat("vend_body", (0.72, 0.06, 0.05), 0.32, coat=0.5)
    white = mat("vend_white", (0.85, 0.85, 0.83), 0.35)
    box("body", (-w / 2, 0, 0.06), (w / 2, d, h), body, bevel=0.015)
    box("plinth", (-w / 2 + 0.03, 0.03, 0), (w / 2 - 0.03, d - 0.03, 0.06), m["black"])
    box("door_low", (-w / 2 + 0.03, -0.03, 0.12), (w / 2 - 0.03, 0.0, 0.97), white, bevel=0.006)   # under the display
    box("door_side_l", (-w / 2 + 0.03, -0.03, 0.97), (-0.455, 0.0, 1.78), white)
    box("door_side_r", (0.455, -0.03, 0.97), (w / 2 - 0.03, 0.0, 1.78), white)
    box("door_top", (-w / 2 + 0.03, -0.03, 1.77), (w / 2 - 0.03, 0.0, h - 0.05), white, bevel=0.006)
    # display: recessed lit box with cans
    box("disp_back", (-0.44, 0.05, 0.98), (0.44, 0.06, 1.62), mat("vend_disp", (0.9, 0.95, 1.0), 0.3, emit=(0.86, 0.93, 1.0), strength=1.1))
    for side in (-0.445, 0.435):
        box("disp_side", (side, -0.03, 0.98), (side + 0.01, 0.06, 1.62), m["alu"])
    for r in range(3):
        z = 1.0 + r * 0.205
        box("disp_shelf", (-0.44, -0.02, z), (0.44, 0.05, z + 0.012), m["alu"])
        for k in range(8):
            x = -0.39 + k * 0.111; col = rnd.choice([(0.8, 0.1, 0.08), (0.1, 0.28, 0.75), (0.92, 0.72, 0.12), (0.08, 0.5, 0.25),
                                                      (0.9, 0.9, 0.88), (0.35, 0.2, 0.1), (0.95, 0.45, 0.1)])
            cyl("can", (x, 0.015, z + 0.012), (x, 0.015, z + 0.15), 0.032, mat(f"can_{col[0]}_{col[1]}", col, 0.25, 0.7), seg=16)
            cbox("price", (x, -0.022, z - 0.01), (0.07, 0.008, 0.022), mat("price_lcd", (0.1, 0.12, 0.1), 0.3, emit=(0.4, 1.0, 0.55), strength=0.8))
            cbox("btn", (x, -0.024, z - 0.035), (0.03, 0.01, 0.016), mat("btn_lit", (0.2, 0.5, 1.0), 0.3, emit=(0.3, 0.6, 1.0), strength=1.2))
    box("disp_glass", (-0.445, -0.032, 0.98), (0.445, -0.028, 1.62), m["glass"])
    # header with lit text
    box("header", (-0.45, -0.035, 1.64), (0.45, -0.025, 1.76), mat("vend_head", (0.95, 0.97, 1.0), 0.3, emit=(0.95, 0.97, 1.0), strength=0.9))
    text("header_text", "つめた～い", (0, -0.038, 1.7), 0.075, mat("vend_blue", (0.05, 0.2, 0.7), 0.4), extrude=0.001)
    # money panel, flap
    box("panel", (0.2, -0.05, 0.62), (0.44, -0.02, 0.94), m["steel_dk"], bevel=0.005)
    cbox("coin", (0.27, -0.052, 0.86), (0.05, 0.006, 0.012), m["black"])
    cbox("bill", (0.36, -0.052, 0.78), (0.1, 0.006, 0.012), m["black"])
    cbox("lcd", (0.32, -0.052, 0.7), (0.12, 0.006, 0.04), mat("lcd_red", (0.2, 0.02, 0.02), 0.2, emit=(1.0, 0.15, 0.08), strength=1.0))
    box("flap_recess", (-0.4, -0.03, 0.2), (0.3, 0.12, 0.42), m["black"])
    box("flap", (-0.38, -0.045, 0.22), (0.28, -0.035, 0.4), mat("flap", (0.06, 0.06, 0.07), 0.2, alpha=0.6))
    box("change", (0.33, -0.05, 0.25), (0.43, 0.0, 0.33), m["black"])
    box("bin", (w / 2 + 0.03, 0.15, 0), (w / 2 + 0.33, 0.55, 0.8), mat("bin_blue", (0.08, 0.2, 0.5), 0.5), bevel=0.01)
    cyl("bin_hole", (w / 2 + 0.18, 0.35, 0.8), (w / 2 + 0.18, 0.35, 0.805), 0.06, m["black"], seg=16)
    light("vend_light", "POINT", (0, -0.45, 1.3), 25, (0.8, 0.9, 1.0), 0.4)


def utility_pole(variant=0):
    """Concrete utility pole 9.5 m with two crossarms, insulators, a transformer drum, step bolts, a striped guard at
    the foot and a street-address plate. Wire anchors (for kit_scene / MS.street catenaries) in meta.anchors."""
    m = M()
    pole = mat_tex("pole_concrete", tex_set("concrete_wall_008", "pole_concrete", tint=(0.62, 0.62, 0.6), rough=(0.5, 0.9)))
    cyl("pole", (0, 0, 0), (0, 0, 9.5), 0.17, pole, seg=24, r1=0.11, tile=0.8)
    for z, w in ((8.9, 1.5), (8.2, 1.2)):
        box("crossarm", (-w / 2, -0.06, z - 0.05), (w / 2, 0.06, z + 0.05), m["steel_dk"])
        for x in np.linspace(-w / 2 + 0.08, w / 2 - 0.08, 4):
            if abs(x) < 0.15: continue
            cyl("insulator", (x, 0, z + 0.05), (x, 0, z + 0.16), 0.035, mat("porcelain", (0.85, 0.85, 0.82), 0.2), seg=12)
        box("brace", (-0.03, -0.03, z - 0.45), (0.03, 0.03, z - 0.05), m["steel_dk"])
    cyl("transformer", (0.38, 0, 6.6), (0.38, 0, 7.5), 0.22, mat("transformer", (0.52, 0.55, 0.52), 0.45, 0.3), seg=24)
    cyl("tr_lid", (0.38, 0, 7.5), (0.38, 0, 7.56), 0.24, mat("transformer", (0.52, 0.55, 0.52), 0.45, 0.3), seg=24)
    for z in (6.8, 7.3): box("tr_band", (0.1, -0.04, z - 0.03), (0.38, 0.04, z + 0.03), m["steel_dk"])
    tube("tr_lead", [(0.38, 0, 7.56), (0.38, 0, 7.9), (0.25, 0, 8.2)], 0.012, m["cable"])
    for k in range(10):  # step bolts
        z = 2.4 + k * 0.42; ang = (k % 2) * math.pi
        cyl("step", (0, 0, z), (0.32 * math.cos(ang), 0.32 * math.sin(ang), z), 0.012, m["steel_dk"], seg=6)
    stripe = gen_tex("guard_stripe", lambda u, v: np.where(((u + v) * 6 % 1 < 0.5)[..., None],
                     np.array([0.9, 0.7, 0.05], np.float32), np.array([0.03, 0.03, 0.03], np.float32)), 256)
    cyl("guard", (0, 0, 0.3), (0, 0, 1.8), 0.185, mat("guard", (1, 1, 1), 0.5, base_tex=stripe), seg=24)
    box("addr", (-0.14, -0.2, 2.1), (0.14, -0.17, 2.7), mat("addr_blue", (0.05, 0.12, 0.35), 0.4))
    text("addr_text", "代沢二丁目", (0, -0.202, 2.4), 0.06, mat("addr_white", (0.95, 0.95, 0.95), 0.4), vertical=True, extrude=0.0005)
    # streetlight arm with a small LED head (cool, a real light)
    tube("lamp_arm", [(0, 0, 5.6), (0, -0.6, 5.9), (0, -1.1, 5.95)], 0.03, m["steel_dk"])
    box("lamp_head", (-0.08, -1.3, 5.88), (0.08, -1.0, 5.96), m["steel_dk"])
    box("lamp_lens", (-0.06, -1.28, 5.875), (0.06, -1.02, 5.88), mat("led", (1, 1, 1), 0.2, emit=(0.85, 0.92, 1.0), strength=3.0))
    light("pole_light", "SPOT", (0, -1.15, 5.85), 120, (0.85, 0.92, 1.0), 0.05)


def ground_asphalt(variant=0):
    """4 x 4 m tile of wet dark asphalt: darker and cooler than dry, gloss + flattened normals where water stands
    (puddle mask baked into the maps, tileable). Subdivided so three.js shadows and fog have vertices."""
    t = tex_set("asphalt_02", "asphalt_wet", tint=(0.42, 0.44, 0.5), rough=(0.18, 0.55), wet=dict(puddles=0.32, dark=0.45, seed=7))
    mm = mat_tex("asphalt_wet", t, normal=0.6)
    bm = bmesh.new(); bmesh.ops.create_grid(bm, x_segments=8, y_segments=8, size=2.0)
    o = mesh_obj("asphalt", bm, mm, tile=4.0)


def kerb(variant=0):
    """4 m kerb + gutter strip: concrete kerb stones with joints and a steel gutter grate every 2 m."""
    m = M()
    for k in range(4):
        x = -2 + k
        box("kerb", (x + 0.005, 0, 0), (x + 0.995, 0.18, 0.12), m["conc"], bevel=0.012, tile=1.2)
    box("gutter", (-2, -0.32, 0), (2, 0, 0.02), m["conc"], tile=1.2)
    for x0 in (-1.6, 0.4):
        box("grate", (x0, -0.3, 0.018), (x0 + 1.0, -0.04, 0.026), m["steel_dk"])
        for k in range(16): cbox("grate_slot", (x0 + 0.05 + k * 0.06, -0.17, 0.027), (0.025, 0.22, 0.002), m["black"])


# ---------------------------------------------------------------- more facades and ground floors (variety)
def tile_tex():
    """Small brown mosaic wall tiles with pale grout and per-tile tone jitter."""
    def f(u, v):
        nu, nv = 44, 21
        iu, iv = np.floor(u * nu), np.floor(v * nv)
        fu, fv = u * nu - iu, v * nv - iv
        rnd = (np.sin(iu * 12.9898 + iv * 78.233) * 43758.5453) % 1.0
        grout = ((fu < 0.07) | (fv < 0.07))[..., None]
        tile = np.array([0.42, 0.3, 0.22], np.float32) * (0.82 + 0.3 * rnd[..., None])
        return np.where(grout, np.array([0.62, 0.6, 0.55], np.float32), tile)
    return gen_tex("mosaic_tile", f, 1024)


def facade_tile(variant=0):
    """Brown mosaic-tile apartment floor: two tall windows (one lit cool, one frosted dark), window hoods, a tiled
    band, a gas meter box and an AC on a wall bracket."""
    m = M(); rnd = random.Random(61 + variant); h = FLOOR_H
    tm = mat("mosaic", (1, 1, 1), 0.55, base_tex=tile_tex())
    holes = [(-1.45, -0.55, 0.7, 2.35), (0.55, 1.45, 0.7, 2.35)]
    wall_with_holes(m, tm, h, holes, tile=2.0)
    window(m, *holes[0], lit=(0.78, 0.86, 1.0), rnd=rnd)
    window(m, *holes[1], frosted=True, rnd=rnd)
    for x0, x1, *_ in holes:   # window hoods
        box("hood", (x0 - 0.12, -0.32, 2.42), (x1 + 0.12, 0, 2.48), m["conc"], tile=1.2)
    box("band", (-W / 2, -0.05, h - 0.16), (W / 2, 0, h), m["conc"], tile=1.5)
    ac_unit(m, 0.0, 1.45, w=0.66, h=0.5)
    drain_pipe(m, -1.86, h)
    box("gasbox", (1.62, -0.16, 0.9), (1.92, 0, 1.35), m["pvc"], bevel=0.01)
    cables(m, h - 0.4, 2, seed=9 + variant)


def facade_signboard(variant=0):
    """A floor of bars: a wide lit sign band (lit panel, ink letters that survive exposure) over a ribbon window
    with lit blinds. Reads from the street and from the air."""
    m = M(); rnd = random.Random(71 + variant); h = FLOOR_H
    hole = (-1.8, 1.8, 0.55, 1.65)
    wall_with_holes(m, m["plaster_dk"], h, [hole])
    window(m, *hole, lit=(1.0, 0.55, 0.62), rnd=rnd)
    for k in range(9):  # blinds across the ribbon window
        box("blind", (-1.75, -0.08, 0.7 + k * 0.11), (1.75, -0.075, 0.73 + k * 0.11), mat("blind", (0.75, 0.72, 0.66), 0.7))
    panel = (0.25, 0.55, 1.0) if variant % 2 == 0 else (1.0, 0.85, 0.25)
    face = mat(f"band_face_{variant}", panel, 0.4, emit=panel, strength=1.0)
    box("band_box", (-1.9, -0.28, 1.86), (1.9, -0.02, 2.62), m["steel_dk"], bevel=0.01)
    box("band_face", (-1.84, -0.284, 1.92), (1.84, -0.28, 2.56), face)
    txt = "カラオケ" if variant % 2 == 0 else "麻雀"
    text("band_text", txt, (0, -0.29, 2.24), 0.44, mat("band_ink", (0.98, 0.98, 0.98), 0.5), extrude=0.004)
    box("band_lip", (-1.92, -0.3, 2.62), (1.92, 0.0, 2.66), m["steel_dk"])
    drain_pipe(m, 1.95, h)


def shopfront_izakaya(variant=0):
    """An open izakaya front: lattice sliding doors pushed aside, a red noren, a deep warm room with a long counter,
    bottles on lit shelves, paper menus on the wall and two pendant lamps; a lit andon at the door."""
    m = M(); rnd = random.Random(81 + variant); h = GROUND_H; D = 3.0
    warm = (1.0, 0.58, 0.3)
    box("pillar_l", (-W / 2, -0.05, 0), (-W / 2 + 0.2, 0.2, h), m["cedar"], tile=1.2)
    box("pillar_r", (W / 2 - 0.2, -0.05, 0), (W / 2, 0.2, h), m["cedar"], tile=1.2)
    box("lintel", (-W / 2, -0.1, 2.3), (W / 2, 0.2, h), m["cedar"], tile=1.2)
    box("roof_eave", (-W / 2 - 0.05, -0.55, 2.6), (W / 2 + 0.05, 0.0, 2.66), m["steel_dk"])
    for x0 in (-W / 2 + 0.2, W / 2 - 1.05):   # lattice doors pushed to the sides
        box("door_frame", (x0, 0.04, 0), (x0 + 0.85, 0.08, 2.28), m["wood"])
        for k in range(12): box("lattice", (x0 + 0.05 + k * 0.066, 0.02, 0.05), (x0 + 0.075 + k * 0.066, 0.04, 2.23), m["cedar"])
    nm = mat("noren_red", (0.42, 0.03, 0.03), 0.95)
    cyl("noren_pole", (-1.1, -0.12, 2.26), (1.1, -0.12, 2.26), 0.015, m["wood"], seg=8)
    for k in range(4):
        a = -1.08 + k * 0.545
        box("noren_panel", (a, -0.125, 1.5), (a + 0.52, -0.115, 2.25), nm)
    text("noren_text", "酒", (0, -0.131, 1.85), 0.38, mat("noren_white", (0.95, 0.93, 0.88), 0.9), extrude=0.001)
    wall_in = mat("izakaya_wall", (0.55, 0.42, 0.3), 0.85)
    box("in_floor", (-W / 2 + 0.2, 0.2, -0.02), (W / 2 - 0.2, D, 0.0), m["conc"], tile=1.0)
    box("in_back", (-W / 2 + 0.2, D, 0), (W / 2 - 0.2, D + 0.05, h), wall_in)
    box("in_left", (-W / 2 + 0.15, 0.2, 0), (-W / 2 + 0.2, D, h), wall_in)
    box("in_right", (W / 2 - 0.2, 0.2, 0), (W / 2 - 0.15, D, h), wall_in)
    box("in_ceil", (-W / 2 + 0.2, 0.2, 2.5), (W / 2 - 0.2, D, 2.52), m["cedar"])
    for k in range(7):  # paper menu strips on the back wall
        x = -1.6 + k * 0.32
        box("menu", (x, D - 0.01, 1.75), (x + 0.22, D, 2.35), mat("menu_paper", (0.85, 0.8, 0.66), 0.9))
        text("menu_txt", rnd.choice(["焼鳥", "枝豆", "刺身", "冷奴", "唐揚"]), (x + 0.11, D - 0.015, 2.05), 0.09,
             mat("menu_ink", (0.05, 0.04, 0.03), 0.8), extrude=0.0005, vertical=True)
    for s in range(3):  # lit bottle shelf on the right wall
        z = 1.0 + s * 0.34
        box("shelf", (1.25, D - 1.4, z), (1.8, D - 0.1, z + 0.02), m["wood"])
        box("shelf_glow", (1.79, D - 1.4, z + 0.02), (1.8, D - 0.1, z + 0.3), mat("shelf_glow", (1, 0.8, 0.55), 0.5, emit=(1.0, 0.7, 0.4), strength=1.2))
        for k in range(9):
            y = D - 1.35 + k * 0.14; col = rnd.choice([(0.1, 0.3, 0.12), (0.35, 0.2, 0.05), (0.85, 0.85, 0.82), (0.05, 0.05, 0.06)])
            cyl("bottle", (1.5, y, z + 0.02), (1.5, y, z + 0.02 + rnd.uniform(0.22, 0.3)), 0.04, mat(f"bottle_{col[0]}", col, 0.1), seg=10)
    box("counter", (-1.6, 1.3, 0), (1.1, 1.75, 1.0), m["cedar"], tile=1.0)
    box("counter_top", (-1.65, 1.25, 1.0), (1.15, 1.8, 1.05), m["wood"])
    for k in range(4):
        x = -1.3 + k * 0.7
        cyl("stool_leg", (x, 0.95, 0), (x, 0.95, 0.66), 0.03, m["steel_dk"], seg=8)
        cyl("stool_seat", (x, 0.95, 0.66), (x, 0.95, 0.72), 0.17, mat("seat_red", (0.4, 0.05, 0.04), 0.5), seg=20)
        cyl("mug", (x + 0.1, 1.45, 1.05), (x + 0.1, 1.45, 1.2), 0.045, mat("beer", (0.9, 0.6, 0.12), 0.15), seg=12)
    for x in (-0.9, 0.5):
        cyl("pend_cord", (x, 1.5, 2.5), (x, 1.5, 1.95), 0.004, m["black"], seg=6)
        cyl("pend_shade", (x, 1.5, 1.86), (x, 1.5, 1.98), 0.16, mat("shade", (0.9, 0.7, 0.4), 0.6, emit=(1.0, 0.68, 0.38), strength=1.6), seg=20, r1=0.06)
    light("izakaya_light", "POINT", (-0.2, 1.6, 2.1), 55, warm, 0.5)
    box("andon", (1.35, -0.55, 0.0), (1.65, -0.25, 0.9), mat("andon", (0.95, 0.9, 0.8), 0.6, emit=(1.0, 0.86, 0.66), strength=1.1))
    text("andon_txt", "やきとり", (1.5, -0.556, 0.48), 0.11, mat("andon_ink", (0.12, 0.04, 0.03), 0.7), extrude=0.001, vertical=True)


# ---------------------------------------------------------------- rooftops (read from the air: the map)
def roof_tex():
    """Weathered roof membrane: grey sheet with darker seams every 1 m and a few tar patches."""
    def f(u, v):
        n = periodic_noise(u.shape[0], 4.0, 3)
        seam = ((u * 4 % 1) < 0.012) | ((v * 4 % 1) < 0.012)
        c = np.array([0.36, 0.37, 0.38], np.float32) * (0.85 + 0.25 * n[..., None])
        c = np.where(seam[..., None], c * 0.6, c)
        patch = (periodic_noise(u.shape[0], 7.0, 5) > 0.72)[..., None]
        return np.where(patch, c * 0.55, c)
    return gen_tex("roof_membrane", f, 1024)


def roof_deck(variant=0):
    """Flat roof 4.0 x 6.0 m behind a parapet: membrane deck, low back curb, a roof drain and a duct run. Sits on the
    last floor like `parapet` (y = 0 at the facade front); the deck spans y 0.25..6."""
    m = M(); dk = mat("roof_deck", (1, 1, 1), 0.6, base_tex=roof_tex())
    box("deck", (-W / 2, 0.25, 0.01), (W / 2, 6.0, 0.06), dk, tile=4.0)
    box("curb_back", (-W / 2, 5.8, 0.06), (W / 2, 6.0, 0.45), m["conc"], tile=1.5)
    box("cap_back", (-W / 2, 5.78, 0.45), (W / 2, 6.02, 0.5), m["alu"])
    cyl("drain", (1.6, 5.6, 0.06), (1.6, 5.6, 0.1), 0.08, m["steel_dk"], seg=12)
    box("duct", (-1.8, 3.2, 0.06), (1.8, 3.45, 0.26), m["alu"], bevel=0.01)
    for x in (-1.2, 0.2, 1.4): box("duct_foot", (x, 3.15, 0.06), (x + 0.1, 3.5, 0.1), m["steel_dk"])


def roof_ac(variant=0):
    """Rooftop condenser bank: two top-discharge units (round fan grilles on top read from the air) on a steel base
    frame, refrigerant pipes in a cover duct. 2.4 x 1.0 m."""
    m = M(); fin = mat("fin", (0.5, 0.52, 0.5), 0.5, 0.6)
    box("base", (-1.25, -0.5, 0), (1.25, 0.5, 0.12), m["steel_dk"])
    for x in (-0.6, 0.6):
        box("unit", (x - 0.52, -0.38, 0.12), (x + 0.52, 0.38, 1.45), m["ac"], bevel=0.02)
        for k in range(14):
            z = 0.2 + k * 0.085
            box("fin", (x - 0.5, -0.392, z), (x + 0.5, -0.382, z + 0.03), fin)
        cyl("fan_ring", (x, 0, 1.45), (x, 0, 1.52), 0.4, m["steel_dk"], seg=32)
        cyl("fan_hole", (x, 0, 1.5), (x, 0, 1.525), 0.36, m["black"], seg=32)
        for a in range(4):
            ang = a * math.pi / 4
            cyl("grille", (x - 0.36 * math.cos(ang), -0.36 * math.sin(ang), 1.53), (x + 0.36 * math.cos(ang), 0.36 * math.sin(ang), 1.53), 0.008, m["alu"], seg=6)
        cyl("hub", (x, 0, 1.49), (x, 0, 1.54), 0.07, m["alu"], seg=16)
    box("pipe_duct", (1.15, -0.1, 0.12), (1.4, 0.1, 0.6), m["ac"])
    box("pipe_duct_run", (1.15, -0.1, 0.0), (1.4, 2.0, 0.18), m["ac"])


def panel_tex():
    def f(u, v):
        seam = ((u * 4 % 1) < 0.03) | ((v * 3 % 1) < 0.04)
        c = np.array([0.72, 0.76, 0.74], np.float32)
        return np.where(seam[..., None], c * 0.72, c)
    return gen_tex("frp_panel", f, 512)


def roof_tank(variant=0):
    """FRP panel water tank 2.0 x 1.5 x 1.5 m on a 0.9 m steel stand, with a ladder and a manhole on top."""
    m = M(); pm = mat("frp", (1, 1, 1), 0.55, base_tex=panel_tex())
    for x in (-0.9, 0.9):
        for y in (-0.65, 0.65): box("leg", (x - 0.05, y - 0.05, 0), (x + 0.05, y + 0.05, 0.9), m["steel_dk"])
    for y in (-0.65, 0.65): box("beam", (-1.0, y - 0.05, 0.82), (1.0, y + 0.05, 0.9), m["steel_dk"])
    box("tank", (-1.0, -0.75, 0.9), (1.0, 0.75, 2.4), pm, bevel=0.03, tile=2.0)
    cyl("manhole", (0.4, 0.2, 2.4), (0.4, 0.2, 2.47), 0.28, mat("frp_lid", (0.6, 0.64, 0.62), 0.5), seg=24)
    cyl("vent", (-0.5, -0.3, 2.4), (-0.5, -0.3, 2.62), 0.05, m["pvc"], seg=10)
    for y in (-0.25, 0.25): box("ladder_rail", (1.02, y - 0.02, 0), (1.06, y + 0.02, 2.5), m["alu"])
    for k in range(8): box("ladder_rung", (1.02, -0.25, 0.3 + k * 0.28), (1.06, 0.25, 0.32 + k * 0.28), m["alu"])
    cyl("pipe", (-1.0, 0.4, 1.0), (-1.4, 0.4, 1.0), 0.04, m["pvc"], seg=10)
    cyl("pipe_dn", (-1.4, 0.4, 1.0), (-1.4, 0.4, 0.0), 0.04, m["pvc"], seg=10)


def roof_antenna(variant=0):
    """TV antenna mast (3.3 m) with two Yagi arrays and guy wires, plus a satellite dish on a post."""
    m = M()
    box("foot", (-0.25, -0.25, 0), (0.25, 0.25, 0.12), m["conc"])
    cyl("mast", (0, 0, 0.12), (0, 0, 3.3), 0.025, m["alu"], seg=10)
    for z, n in ((2.9, 9), (2.3, 7)):
        cyl("boom", (0, -0.9, z), (0, 0.6, z), 0.012, m["alu"], seg=6)
        for k in range(n):
            y = -0.85 + k * 1.4 / n; w = 0.36 - k * 0.018
            cyl("element", (-w, y, z), (w, y, z), 0.005, m["alu"], seg=4)
    for a in range(3):
        ang = a * 2 * math.pi / 3
        cyl("guy", (0, 0, 2.6), (1.4 * math.cos(ang), 1.4 * math.sin(ang), 0.02), 0.003, m["steel_dk"], seg=4)
    dish = mat("dish", (0.82, 0.82, 0.8), 0.45)
    cyl("dish_post", (1.2, -0.6, 0), (1.2, -0.6, 0.7), 0.03, m["steel_dk"], seg=8)
    sphere("dish", (1.2, -0.75, 0.95), 0.32, dish, seg=24, rings=12, scale=(1, 0.25, 1))
    cyl("lnb_arm", (1.2, -0.8, 0.75), (1.2, -1.15, 0.95), 0.01, m["steel_dk"], seg=6)


def stair_house(variant=0):
    """Rooftop stair house 2.6 x 2.4 x 2.6 m: plaster box, steel door with a small bulkhead lamp, a vent and a slab
    roof."""
    m = M()
    box("body", (-1.3, -1.2, 0), (1.3, 1.2, 2.6), m["plaster"], tile=2.0)
    box("slab", (-1.4, -1.3, 2.6), (1.4, 1.3, 2.72), m["conc"], tile=2.0)
    box("door", (-0.45, -1.23, 0.05), (0.45, -1.2, 2.05), mat("door_steel", (0.35, 0.38, 0.36), 0.45, 0.6))
    box("door_frame", (-0.5, -1.24, 0.0), (0.5, -1.2, 2.1), m["steel_dk"])
    cbox("handle", (0.3, -1.25, 1.0), (0.12, 0.02, 0.03), m["alu"])
    box("lamp_base", (-0.09, -1.28, 2.2), (0.09, -1.2, 2.4), m["steel_dk"])
    box("lamp", (-0.07, -1.3, 2.23), (0.07, -1.27, 2.37), mat("bulkhead", (1, 0.95, 0.8), 0.3, emit=(1.0, 0.85, 0.6), strength=2.0))
    box("vent", (0.8, -1.22, 1.9), (1.15, -1.2, 2.25), m["alu"])
    cyl("vent_pipe", (0.8, 0.6, 2.72), (0.8, 0.6, 3.1), 0.06, m["alu"], seg=10)


# ---------------------------------------------------------------- road markings (intersections)
def _asphalt_tile():
    t = tex_set("asphalt_02", "asphalt_wet", tint=(0.42, 0.44, 0.5), rough=(0.18, 0.55), wet=dict(puddles=0.32, dark=0.45, seed=7))
    mm = mat_tex("asphalt_wet", t, normal=0.6)
    bm = bmesh.new(); bmesh.ops.create_grid(bm, x_segments=8, y_segments=8, size=2.0)
    mesh_obj("asphalt", bm, mm, tile=4.0)


def paint():
    return mat("road_paint", (0.78, 0.78, 0.74), 0.35)


def ground_crossing(variant=0):
    """4 x 4 m wet asphalt with a zebra crossing: 0.45 m bars along the street (Y), across the full width."""
    _asphalt_tile(); p = paint()
    for k in range(5):
        x = -1.8 + k * 0.9
        box("zebra", (x, -1.5, 0.0), (x + 0.45, 1.5, 0.004), p)


def ground_tomare(variant=0):
    """4 x 4 m wet asphalt with a stop line and 止まれ painted to read from a car driving toward +Y."""
    _asphalt_tile(); p = paint()
    box("stop_line", (-1.8, 1.55, 0.0), (1.8, 1.85, 0.004), p)
    text("tomare", "止まれ", (0, -0.2, 0.002), 0.95, p, rot=(0, 0, 0), extrude=0.0015)
    for x in (-1.85, 1.75): box("edge_line", (x, -2.0, 0.0), (x + 0.1, 2.0, 0.004), p)


def ground_edge(variant=0):
    """4 x 4 m wet asphalt with the white edge lines of a Tokyo backstreet (no kerbs, 0.1 m lines near each side)."""
    _asphalt_tile(); p = paint()
    for x in (-1.85, 1.75): box("edge_line", (x, -2.0, 0.0), (x + 0.1, 2.0, 0.004), p)


def debrand(c, stem):
    """Paint the maker's engravings out of Camera_01 (lens ring name row, top-plate maker text): the hero is an
    unbranded camera. c is the diffuse as rows from the top; regions are fractions of the map."""
    regions = {"lens_body": [(0.0, 0.385, 0.198, 0.234)], "body": [(0.6, 0.875, 0.562, 0.662)]}
    key = next((k for k in regions if f"Camera_01_{k}_diff" in stem), None)
    if not key: return c
    h, w = c.shape[:2]
    for x0, x1, y0, y1 in regions[key]:
        r = c[int(y0 * h):int(y1 * h), int(x0 * w):int(x1 * w)]
        lum = r.mean(-1); ink = (lum > 0.09) & ((r[..., 0] - r[..., 2]) < 0.15)
        dark = np.median(r[lum < 0.06], axis=0) if (lum < 0.06).any() else np.array([0.02, 0.02, 0.02], np.float32)
        r[ink] = dark
    return c


def pack_orm(pid, tex):
    """A roughness-only map (Poly Haven *_rough) wired as G of metallicRoughness makes the glTF exporter composite a
    new image, which fails to save as WebP. Pack our own ORM (R 1, G rough, B 0) and wire G and B, so the exporter
    takes the image as is."""
    for m_ in bpy.data.materials:
        if not m_.node_tree: continue
        N = m_.node_tree.nodes; L = m_.node_tree.links
        b = next((n for n in N if n.type == "BSDF_PRINCIPLED"), None)
        if not b or not b.inputs["Roughness"].is_linked: continue
        sep = b.inputs["Roughness"].links[0].from_node
        if sep.type not in ("SEPCOLOR", "SEPARATE_COLOR"): continue
        if b.inputs["Metallic"].is_linked:      # metallicFactor 0 comes in as Blue x 0 through a Math node: drop it
            src = b.inputs["Metallic"].links[0].from_node
            if src.type != "MATH": continue
            N.remove(src)
        img_n = sep.inputs[0].links[0].from_node if sep.inputs[0].is_linked else None
        if not img_n or img_n.type != "TEX_IMAGE" or not img_n.image: continue
        im = img_n.image
        if im.size[0] > tex: im.scale(tex, tex)
        w, h = im.size
        out = os.path.join(TEX, pid, os.path.splitext(os.path.basename(im.filepath))[0].replace("_rough", "_orm") + ".jpg")
        if not os.path.exists(out):
            px = np.array(im.pixels[:], np.float32).reshape(h, w, 4)
            orm = np.ones_like(px); orm[..., 1] = px[..., 1]; orm[..., 2] = 0.0
            new = bpy.data.images.new(m_.name + "_orm", w, h); new.colorspace_settings.name = "Non-Color"
            new.pixels[:] = orm.ravel(); new.filepath_raw = out; new.file_format = "JPEG"; new.save()
        else:
            new = bpy.data.images.load(out, check_existing=True); new.colorspace_settings.name = "Non-Color"
        img_n.image = new
        L.new(sep.outputs[2], b.inputs["Metallic"])


# ---------------------------------------------------------------- Poly Haven props (CC0), re-exported for the kit
def polyhaven(pid, scale=1.0, rot_z=0.0, tex=1024, grade=None, decimate=None):
    def build(variant=0):
        import shutil
        d = os.path.join(SRC, "polyhaven", pid)
        before = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=os.path.join(d, pid + "_2k.gltf"))
        objs = [o for o in bpy.data.objects if o not in before]
        coll = bpy.context.scene.collection.children[-1]
        for o in objs:
            for c in list(o.users_collection): c.objects.unlink(o)
            coll.objects.link(o)
        # move images to the kit texture folder at `tex` px (web size); the .blend points at those
        for im in list(bpy.data.images):
            if not im.filepath or im.size[0] <= 0: continue
            stem = os.path.splitext(os.path.basename(im.filepath))[0]
            graded = grade and "_diff" in stem
            out = os.path.join(TEX, pid, stem + ("_g" if graded else "") + f"_{tex}.jpg")
            if graded or not os.path.exists(out):   # a graded map is redone every build: the grade may have changed
                if im.size[0] > tex: im.scale(tex, tex)
                os.makedirs(os.path.dirname(out), exist_ok=True)
                if graded:
                    n = im.size[0]; px = np.array(im.pixels[:], np.float32).reshape(im.size[1], n, 4)
                    px[..., :3] = np.clip(grade(px[::-1, :, :3].copy(), stem)[::-1], 0, 1); im.pixels[:] = px.ravel()
                im.filepath_raw = out; im.file_format = "JPEG"; im.save()
            else:
                im.filepath = out; im.reload()
            im.scale(tex, tex)   # a reload can keep the 2k buffer (seen: 2k WebP in the GLB from a 1k file)
        pack_orm(pid, tex)
        if decimate:
            for o in objs:
                if o.type == "MESH":
                    d_ = o.modifiers.new("dec", "DECIMATE"); d_.ratio = decimate
        root_objs = [o for o in objs if o.parent is None]
        for o in root_objs:
            o.matrix_world = Matrix.Rotation(rot_z, 4, "Z") @ Matrix.Scale(scale, 4) @ o.matrix_world
        bpy.context.view_layer.update()
    return build


ASSETS = {
    # name: (builder, kind, tags, about)
    "facade-plaster": (facade_plaster, "floor", ["facade", "floor-module", "window", "ac-unit", "cables"],
                       "Upper-floor module 4.0 x 2.8 m: grey plaster, two recessed aluminium windows (one lit, one barred), AC unit, drain pipe, cable run."),
    "facade-balcony": (facade_balcony, "floor", ["facade", "floor-module", "balcony", "laundry"],
                       "Upper-floor module 4.0 x 2.8 m: dark plaster, sliding door onto a balcony with picket railing, laundry, AC unit."),
    "facade-siding": (facade_siding, "floor", ["facade", "floor-module", "corrugated", "meters", "cables"],
                      "Upper-floor module 4.0 x 2.8 m: corrugated metal siding, frosted barred window, meters, diagonal cable bundle, AC unit."),
    "shopfront-kissa": (shopfront_kissa, "ground", ["shopfront", "ground-module", "interior", "noren", "emissive"],
                        "Ground module 4.0 x 3.0 m: kissaten front with lit fascia letters, a warm room behind glass (shelves, counter, pendant), noren door."),
    "shutter-front": (shutter_front, "ground", ["shopfront", "ground-module", "shutter", "closed"],
                      "Ground module 4.0 x 3.0 m: closed shop, roller shutter, side door, vent, a notice taped on."),
    "parapet": (parapet, "roof", ["roof", "parapet", "water-tank"], "Roof cap 4.0 m: parapet, coping, rooftop rail, water tank."),
    "awning": (awning, "attach", ["awning", "canvas"], "Striped canvas awning 3.6 m with valance and steel arms. Pivot at the wall head bar."),
    "lantern": (lantern, "attach", ["lantern", "chochin", "emissive", "light"], "Red paper lantern 0.55 m, emissive paper + a point light. Pivot at the hook, hangs down."),
    "sign-izakaya": (sign_izakaya, "attach", ["sign", "blade-sign", "japanese-text", "emissive"], "Blade light-box sign 居酒屋, real glyph geometry, exposure-safe."),
    "sign-ramen": (sign_ramen, "attach", ["sign", "blade-sign", "japanese-text", "emissive"], "Blade light-box sign らーめん."),
    "sign-kissa": (sign_kissa, "attach", ["sign", "blade-sign", "japanese-text", "emissive"], "Blade light-box sign 喫茶."),
    "sign-snack": (sign_snack, "attach", ["sign", "blade-sign", "japanese-text", "emissive"], "Blade light-box sign スナック (pink)."),
    "vending-machine": (vending_machine, "prop", ["vending-machine", "emissive", "light"], "Drink vending machine with lit display, cans, buttons, bin."),
    "utility-pole": (utility_pole, "prop", ["pole", "wires", "streetlight", "transformer"], "Concrete utility pole 9.5 m, crossarms, transformer, step bolts, LED streetlight."),
    "ground-asphalt-wet": (ground_asphalt, "ground-tile", ["ground", "asphalt", "wet", "puddles", "material"], "4 x 4 m tileable wet asphalt with baked puddle mask."),
    "kerb": (kerb, "ground-tile", ["ground", "kerb", "gutter"], "4 m kerb stones + gutter with steel grates."),
    "facade-tile": (facade_tile, "floor", ["facade", "floor-module", "tile", "window", "ac-unit"], "Brown mosaic-tile floor: two tall windows with hoods, AC, gas box."),
    "facade-signboard": (facade_signboard, "floor", ["facade", "floor-module", "sign", "emissive", "japanese-text"], "Bar floor: lit sign band カラオケ over a ribbon window with lit blinds."),
    "shopfront-izakaya": (shopfront_izakaya, "ground", ["shopfront", "ground-module", "interior", "noren", "emissive", "light"], "Open izakaya front: lattice doors, red noren 酒, deep lit room with counter, bottles, menus, andon."),
    "roof-deck": (roof_deck, "roof", ["roof", "deck", "membrane"], "Flat roof deck 4.0 x 6.0 m behind the parapet: membrane, back curb, drain, duct."),
    "roof-ac": (roof_ac, "prop", ["roof", "ac", "condenser", "clutter"], "Rooftop condenser bank 2.4 x 1.0 m, top fan grilles."),
    "roof-tank": (roof_tank, "prop", ["roof", "water-tank", "clutter"], "FRP panel water tank on a steel stand with ladder."),
    "roof-antenna": (roof_antenna, "prop", ["roof", "antenna", "dish", "clutter"], "TV antenna mast with Yagi arrays, guy wires, satellite dish."),
    "stair-house": (stair_house, "prop", ["roof", "stair-house", "clutter", "emissive"], "Rooftop stair house 2.6 x 2.4 x 2.6 m with door and bulkhead lamp."),
    "ground-crossing": (ground_crossing, "ground-tile", ["ground", "asphalt", "wet", "crosswalk", "intersection"], "4 x 4 m wet asphalt with a zebra crossing."),
    "ground-tomare": (ground_tomare, "ground-tile", ["ground", "asphalt", "wet", "stop", "japanese-text", "intersection"], "4 x 4 m wet asphalt with stop line and 止まれ."),
    "ground-edge": (ground_edge, "ground-tile", ["ground", "asphalt", "wet", "lines"], "4 x 4 m wet asphalt with white edge lines."),
    "cafe-table": (polyhaven("round_wooden_table_01", 0.72, grade=lambda c, stem: (0.2 * c + 0.8 * c.mean(-1, keepdims=True)) * np.array([1.75, 1.5, 1.2], np.float32) + 0.03), "prop", ["table", "polyhaven"], "Poly Haven round_wooden_table_01 at 0.72 (1.0 m wide, 0.72 m tall)."),
    "stool": (polyhaven("wooden_stool_01"), "prop", ["stool", "polyhaven"], "Poly Haven wooden_stool_01."),
    "crate": (polyhaven("plastic_crate_01"), "prop", ["crate", "polyhaven"], "Poly Haven plastic_crate_01."),
    "potted-plant": (polyhaven("potted_plant_01", decimate=0.3), "prop", ["plant", "polyhaven"], "Poly Haven potted_plant_01."),
    "trashbag": (polyhaven("trashbag"), "prop", ["trash", "polyhaven"], "Poly Haven trashbag."),
    "film-camera": (polyhaven("Camera_01", tex=2048, grade=debrand), "hero", ["camera", "film", "rangefinder", "polyhaven", "hero"],
                    "Poly Haven Camera_01: worn black-paint rangefinder with strap, 2k PBR (hero prop)."),
}

SOURCES = {"cafe-table": "round_wooden_table_01", "stool": "wooden_stool_01", "crate": "plastic_crate_01",
           "potted-plant": "potted_plant_01", "trashbag": "trashbag", "film-camera": "Camera_01"}
PH_TEX = {"facade-plaster": ["grey_plaster_02", "concrete_wall_008"], "facade-balcony": ["grey_plaster_02", "concrete_wall_008"],
          "facade-siding": ["corrugated_iron"], "shopfront-kissa": ["japanese_cedar_planks", "wood_table_worn", "concrete_wall_008"],
          "shutter-front": ["painted_metal_shutter", "concrete_wall_008"], "parapet": ["concrete_wall_008"],
          "utility-pole": ["concrete_wall_008"], "ground-asphalt-wet": ["asphalt_02"], "kerb": ["concrete_wall_008"]}

PIVOT = {
    "floor": "centre-bottom-front: x centred on the 4.0 m module, z = 0 at the floor line, front face at y = 0, building toward +Y. Stack at z += 2.8.",
    "ground": "centre-bottom-front: x centred on the 4.0 m module, z = 0 at street level, front face at y = 0. Floors start at z = 3.0.",
    "roof": "centre-bottom-front: sits on top of the last floor module.",
    "attach": "wall mount point at y = 0 (hangs/sticks out toward -Y); place on a wall front.",
    "prop": "centre-bottom: stands on z = 0, front faces -Y.",
    "hero": "centre-bottom: stands on z = 0, lens faces -Y.",
    "ground-tile": "tile centred on x/y, top at z = 0 (kerb: street-side edge at y = 0, kerb toward +Y).",
}
ANCHORS = {"utility-pole": [[-0.6, 0, 9.05], [-0.2, 0, 9.05], [0.2, 0, 9.05], [0.6, 0, 9.05], [-0.4, 0, 8.36], [0.4, 0, 8.36]]}
