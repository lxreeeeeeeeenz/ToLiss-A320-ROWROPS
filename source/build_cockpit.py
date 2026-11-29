"""ROW/ROP cockpit changes for the ToLiss A320, built from untouched originals.
usage: build_cockpit.py <originals_dir> <out_dir> <knob_model_dir>
originals_dir holds knobs.obj, cockpit_INN.obj, panels_main.obj, lamps.obj.
 * ROW/ROP SEL knob: A320 switching knob model by Mark Ayton [MANTOGA], CC BY-NC-SA 4.0
 * first officer's TERR ON ND (cap, bezel, lamps, label, click patch) moved down,
   with the lower tab of its panel plate stretched to suit
"""
import math
import os
import struct
import sys

import numpy as np

from objlib import Obj
from xform import matrix, world
from build_knob import (Mesh, N, R, SHOW, U, UV, DRY_ANGLE, WET_ANGLE, append_geometry,
                        draw_text, read, text_width, write)

FILES = ("knobs.obj", "cockpit_INN.obj", "panels_main.obj", "lamps.obj", "walls_top.obj")
DROP = 0.0319                                   # TERR ON ND moves down this far
DELTA = np.array((0.0, -DROP, DROP * 0.3253))   # stays on the tilted panel
SWEPT = (0.2090, 0.2600, 0.0560, 0.0940)         # flat area the opening passes through
LINE_Y = 0.1100                                 # white divider above the TERR ON ND label
CUT_Y = 0.1300                                  # below this: button cut-out + bottom of tab
KNOB_C = np.array((0.2294, 0.1360, -4.61317))   # on the panel plane


def find(o, start, count):
    (t,) = [t for t in o.tris if t["start"] == start and t["count"] == count]
    return t


def islands(o, t):
    """connected pieces of one TRIS record: [(triangle numbers, lo, hi)]."""
    P = world(o, t)[0]
    key, parent, vk = {}, [], []

    def root(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a
    for p in P:
        k = tuple(np.round(p, 5))
        if k not in key:
            key[k] = len(parent)
            parent.append(len(parent))
        vk.append(key[k])
    for i in range(0, len(vk), 3):
        for a, b in ((vk[i], vk[i + 1]), (vk[i + 1], vk[i + 2])):
            parent[root(a)] = root(b)
    comp = {}
    for i in range(0, len(vk), 3):
        comp.setdefault(root(vk[i]), []).append(i // 3)
    out = []
    for tr in comp.values():
        q = np.concatenate([P[3 * i:3 * i + 3] for i in tr])
        out.append((tr, q.min(0), q.max(0)))
    return out


def island(o, t, tris_n, lo_xy, hi_xy):
    """the one piece with this triangle count and these xy bounds."""
    hit = [i for i in islands(o, t) if len(i[0]) == tris_n
           and np.allclose(i[1][:2], lo_xy, atol=6e-4) and np.allclose(i[2][:2], hi_xy, atol=6e-4)]
    assert len(hit) == 1, (o.path, t["start"], tris_n, lo_xy, len(hit))
    return [t["start"] + 3 * n + k for n in hit[0][0] for k in range(3)]


class Editor:
    def __init__(self, path):
        self.o = Obj(path)
        self.lines, self.nl = read(path)
        self.vt_lines = [i for i, s in enumerate(self.lines) if s.split()[:1] == ["VT"]]
        assert len(self.vt_lines) == len(self.o.vt)
        self.users = {}
        for pos, v in enumerate(self.o.idx):
            self.users.setdefault(v, []).append(pos)
        self.moved = set()

    def move_vertices(self, positions, keep=lambda p: True):
        """move vertices (static geometry only) used at these index positions."""
        positions = set(positions)
        n = 0
        for v in sorted({self.o.idx[p] for p in positions}):
            xyz = np.array(self.o.vt[v][:3])
            if not keep(xyz):
                continue
            outside = [p for p in self.users[v] if p not in positions]
            assert not outside, f"vertex {v} is shared with geometry that must stay"
            assert v not in self.moved
            self.moved.add(v)
            parts = self.lines[self.vt_lines[v]].split()
            for k in range(3):
                parts[1 + k] = f"{xyz[k] + DELTA[k]:.8f}"
            self.lines[self.vt_lines[v]] = "\t".join(parts)
            n += 1
        assert n
        return n

    def set_index(self, pos, value):
        """overwrite one entry of the index table in the file text."""
        if not hasattr(self, "idx_where"):
            self.idx_where = []
            for i, s in enumerate(self.lines):
                p = s.split()
                if p[:1] in (["IDX"], ["IDX10"]):
                    self.idx_where += [(i, k) for k in range(1, len(p))]
            assert len(self.idx_where) == len(self.o.idx)
        line, k = self.idx_where[pos]
        parts = self.lines[line].split()
        parts[k] = str(value)
        self.lines[line] = "\t".join(parts)
        self.o.idx[pos] = value

    def retriangulate(self, positions, weight):
        """Flat triangles joining moving and fixed edges are re-cut for the new shape:
        same corner points, same triangle count, same winding."""
        def moved(v):
            q = np.array(self.o.vt[v][:3])
            return q + max(weight(q), 0.0) * DELTA

        def key(v):
            return tuple(np.round(self.o.vt[v][:3], 5))
        ordered = sorted(positions)
        pool = []
        for i in range(0, len(ordered), 3):
            slot = ordered[i:i + 3]
            ids = [self.o.idx[p] for p in slot]
            ws = [max(weight(np.array(self.o.vt[v][:3])), 0.0) for v in ids]
            flat = all(np.dot(self.o.vt[v][3:6], N) > 0.985 for v in ids)
            q = np.array([self.o.vt[v][:3] for v in ids])
            lo, hi = q.min(0), q.max(0)
            swept = (hi[0] > SWEPT[0] and lo[0] < SWEPT[1] and hi[1] > SWEPT[2] and lo[1] < SWEPT[3]
                     and q[:, 2].min() > -4.70 and q[:, 2].max() < -4.55)
            if flat and min(ws) < 0.999 and (max(ws) > 0 or swept):
                pool.append((slot, ids))
        # connected groups (shared edge)
        parent = list(range(len(pool)))

        def root(a):
            while parent[a] != a:
                parent[a] = parent[parent[a]]
                a = parent[a]
            return a
        seen = {}
        for n, (_, ids) in enumerate(pool):
            for k in range(3):
                e = frozenset((key(ids[k]), key(ids[(k + 1) % 3])))
                if e in seen:
                    parent[root(n)] = root(seen[e])
                seen[e] = n
        groups = {}
        for n in range(len(pool)):
            groups.setdefault(root(n), []).append(pool[n])
        recut = 0
        self.recut_slots = set()
        for tris in groups.values():
            directed, vid = {}, {}
            for _, ids in tris:
                for k in range(3):
                    a, b = key(ids[k]), key(ids[(k + 1) % 3])
                    vid.setdefault(a, ids[k])
                    if (b, a) in directed:
                        del directed[(b, a)]
                    else:
                        directed[(a, b)] = True
            nxt = {}
            for a, b in directed:
                assert a not in nxt, "outline touches itself"
                nxt[a] = b
            loop = [next(iter(nxt))]
            while nxt[loop[-1]] != loop[0]:
                loop.append(nxt[loop[-1]])
            inner = [k for k in vid if k not in nxt]
            assert len(loop) == len(nxt) and len(loop) - 2 + 2 * len(inner) == len(tris), \
                ("group is not a simple outline", len(loop), len(nxt), len(inner), len(tris))
            corners = loop + inner
            pts = [moved(vid[k])[:2] for k in corners]
            outline = len(loop)

            def cross(a, b, c):
                return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
            sign = 1 if sum(pts[i - 1][0] * pts[i][1] - pts[i][0] * pts[i - 1][1]
                            for i in range(outline)) > 0 else -1
            rest, result = list(range(outline)), []
            while len(rest) > 2:
                best = None
                for i in range(len(rest)):
                    a, b, c = rest[i - 1], rest[i], rest[(i + 1) % len(rest)]
                    if cross(pts[a], pts[b], pts[c]) * sign <= 1e-12:
                        continue
                    if any(all(cross(pts[u], pts[v], pts[q]) * sign > -1e-12
                               for u, v in ((a, b), (b, c), (c, a)))
                           for q in rest if q not in (a, b, c)):
                        continue
                    sides = [np.linalg.norm(pts[u] - pts[v]) for u, v in ((a, b), (b, c), (c, a))]
                    quality = abs(cross(pts[a], pts[b], pts[c])) / sum(s * s for s in sides)
                    if best is None or quality > best[0]:
                        best = (quality, i, (a, b, c))
                assert best, "outline crosses itself after the move"
                result.append(best[2])
                rest.pop(best[1])
            for q in range(outline, len(corners)):     # put inner points back
                def inside(t):
                    return min(cross(pts[t[k]], pts[t[(k + 1) % 3]], pts[q]) * sign
                               / np.linalg.norm(pts[t[(k + 1) % 3]] - pts[t[k]]) for k in range(3))
                host = max(result, key=inside)
                assert inside(host) > 1e-6, "inner point falls outside the new shape"
                result.remove(host)
                result += [(host[k], host[(k + 1) % 3], q) for k in range(3)]
            assert len(result) == len(tris)
            for (slot, _), tri in zip(tris, result):
                for p, corner in zip(slot, tri):
                    self.set_index(p, vid[corners[corner]])
                self.recut_slots.add(slot[0])
            recut += len(result)
        # the per-vertex user table follows the new indices
        self.users = {}
        for pos, v in enumerate(self.o.idx):
            self.users.setdefault(v, []).append(pos)
        return recut

    def warp_vertices(self, positions, weight):
        """move vertices by weight(p) * DELTA; positions = the one mesh piece allowed to use them."""
        positions = set(positions)
        w_of = {}
        for v in sorted({self.o.idx[p] for p in positions}):
            xyz = np.array(self.o.vt[v][:3])
            w = weight(xyz)
            if w <= 0:
                continue
            assert all(p in positions for p in self.users[v]), f"vertex {v} is shared"
            assert v not in self.moved
            self.moved.add(v)
            w_of[v] = w
            parts = self.lines[self.vt_lines[v]].split()
            for k in range(3):
                parts[1 + k] = f"{xyz[k] + w * DELTA[k]:.8f}"
            self.lines[self.vt_lines[v]] = "\t".join(parts)
        # no visible triangle of this piece may turn over
        ordered = sorted(positions)
        for i in range(0, len(ordered), 3):
            ids = [self.o.idx[p] for p in ordered[i:i + 3]]
            if not any(v in w_of for v in ids):
                continue
            if ordered[i] in getattr(self, "recut_slots", ()):
                continue        # re-cut for the final shape and orientation-checked there
            before = np.array([self.o.vt[v][:3] for v in ids])
            after = before + np.array([w_of.get(v, 0.0) for v in ids])[:, None] * DELTA

            def area(q):
                a, b = q[1] - q[0], q[2] - q[0]
                return a[0] * b[1] - a[1] * b[0]
            a0, a1 = area(before), area(after)
            assert not (abs(a0) > 2e-6 and a0 * a1 < 0), ("triangle flips", before.round(4).tolist())
        return len(w_of)

    def move_part(self, t):
        """move a whole TRIS record, through its leading ANIM_trans if it has one."""
        if not t["anim"]:
            return self.move_vertices(range(t["start"], t["start"] + t["count"]))
        line, text = t["anim"][0]
        p = text.split()
        assert p[0] == "ANIM_trans" and p[1:4] == p[4:7], text
        sharing = [u for u in self.o.tris if any(a[0] == line for a in u["anim"])]
        assert all(u["start"] == t["start"] for u in sharing), "ANIM_trans moves other parts"
        new = [f"{float(p[1 + k]) + DELTA[k]:.8f}" for k in range(3)]
        indent = self.lines[line - 1][:len(self.lines[line - 1]) - len(self.lines[line - 1].lstrip())]
        self.lines[line - 1] = indent + "\t".join(["ANIM_trans", *new, *new, *p[7:]])


def stl_knob(folder):
    """The A320 switching knob by Mark Ayton [MANTOGA], CC BY-NC-SA 4.0 (Printables).
    STL frame: millimetres, shaft along +z, pointer towards +y."""
    turn = math.radians(-WET_ANGLE)
    Z = np.array(((math.cos(turn), -math.sin(turn), 0), (math.sin(turn), math.cos(turn), 0), (0, 0, 1)))
    M = np.stack((R, U, N)).T @ Z
    mesh = Mesh((0.0, 0.0, 0.0))
    every = []
    for part, colour in (("knob-body", "grey"), ("light-pipe-body", "white"),
                         ("black-line-surrounds", "dark")):
        data = open(os.path.join(folder, f"ecam-switching-knobs-ma22-{part}.stl"), "rb").read()
        count = struct.unpack_from("<I", data, 80)[0]
        assert len(data) == 84 + 50 * count, "not a binary STL"
        rec = np.frombuffer(data[84:], dtype=np.dtype([("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")]))
        tri = rec["v"].astype(float) / 1000.0
        assert np.isfinite(tri).all() and np.abs(tri).max() < 0.05, "unexpected size"
        face = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
        length = np.linalg.norm(face, axis=1)
        tri, face = tri[length > 1e-12], face[length > 1e-12] / length[length > 1e-12, None]
        around = {}
        for i, t in enumerate(tri):
            for p in t:
                around.setdefault(tuple(p.round(6)), []).append(i)
        u0, v0 = UV[colour]
        for i, t in enumerate(tri):
            corners = []
            for p in t:
                near = [face[j] for j in around[tuple(p.round(6))] if face[j] @ face[i] > 0.82]
                n = np.sum(near, axis=0)
                corners.append((M @ p, M @ (n / np.linalg.norm(n))))
            for k, (du, dv) in zip((0, 2, 1), ((0, 0), (0.0006, 0), (0, 0.0006))):   # STL is anticlockwise
                pos, nor = corners[k]
                mesh.idx.append(len(mesh.vt))
                mesh.vt.append((*pos, *nor, u0 + du, v0 + dv))
        every.append(tri.reshape(-1, 3))
    q = np.concatenate(every)
    reach = float(max(q[:, 0].max(), -q[:, 0].min(), q[:, 1].max()))   # skirt / pointer radius
    return mesh, reach, q.max(0) - q.min(0)


def labels(radius):
    m = Mesh(tuple(KNOB_C))
    title_h, small_h = 0.0038, 0.0030
    draw_text(m, "ROW/ROP", -text_width("ROW/ROP", title_h) / 2, radius + 0.0074, title_h)
    for angle, word in ((WET_ANGLE, "WET"), (DRY_ANGLE, "DRY")):
        a = math.radians(angle)
        m.stroke(((radius + 0.0006) * math.sin(a), (radius + 0.0006) * math.cos(a)),
                 ((radius + (0.0019 if word == "WET" else 0.0027)) * math.sin(a),
                  (radius + (0.0019 if word == "WET" else 0.0027)) * math.cos(a)), 0.00055, 0.00035)
        if word == "WET":     # straight up: centred above the knob, under the title
            draw_text(m, word, -text_width(word, small_h) / 2, radius + 0.0039 - small_h / 2, small_h)
        else:
            out = radius + 0.0034
            draw_text(m, word, out * math.sin(a), out * math.cos(a) - small_h / 2, small_h)
    # divider between the knob and TERR ON ND (x/y in panel metres from the knob centre)
    line_y = (LINE_Y - KNOB_C[1]) / U[1]
    m.stroke((0.2160 - KNOB_C[0], line_y), (0.2512 - KNOB_C[0], line_y), 0.00065, 0.00035)
    return m


def build(src, dst, model):
    E = {f: Editor(os.path.join(src, f)) for f in FILES}

    # --- TERR ON ND -------------------------------------------------------
    pm = E["panels_main.obj"]
    main = find(pm.o, 0, 55746)
    pm.move_vertices(island(pm.o, main, 80, (0.2195, 0.1066), (0.2399, 0.1271)))   # bezel
    pm.move_vertices(island(pm.o, main, 2, (0.2176, 0.1056), (0.2420, 0.1276)))
    plate = island(pm.o, main, 823, (0.1284, 0.0913), (0.2532, 0.2387))

    def lower_tab(p):
        if p[1] >= CUT_Y:
            return False
        assert p[0] > 0.208, "cut reaches outside the TERR tab"
        return True
    pm.move_vertices(plate, lower_tab)

    # The plate sits in an opening of the main panel: move the bottom of that
    # opening with it, fading out below so the flat panel is only compressed.
    base_piece = max(islands(pm.o, main), key=lambda i: len(i[0]))
    assert len(base_piece[0]) == 3472
    base_positions = [main["start"] + 3 * n + k for n in base_piece[0] for k in range(3)]
    rim_y, floor_y = 0.0880, 0.0450

    def opening(p):
        x, y, z = p
        top = 0.1035 if x > 0.2575 else 0.1115 if x > 0.2400 else 0.1065   # corner sits higher
        if not (0.2118 < x < 0.2575 and -4.70 < z < -4.55) or y > top:
            return 0.0
        return 1.0 if y >= rim_y else max(0.0, (y - floor_y) / (rim_y - floor_y))
    print("main panel flat triangles re-cut:", pm.retriangulate(base_positions, opening))
    print("main panel opening vertices moved:", pm.warp_vertices(base_positions, opening))

    lm = E["lamps.obj"]
    lm.move_part(find(lm.o, 4038, 6))
    lm.move_part(find(lm.o, 14019, 6))
    lm.move_vertices(island(lm.o, find(lm.o, 6651, 300), 2, (0.2157, 0.1305), (0.2519, 0.1361)))
    lm.move_vertices(island(lm.o, find(lm.o, 11700, 84), 2, (0.2177, 0.1072), (0.2418, 0.1299)))

    wt = E["walls_top.obj"]                                  # 3D head of the tab's screw
    wt.move_vertices(island(wt.o, find(wt.o, 20286, 714), 34, (0.2168, 0.0962), (0.2252, 0.1042)))

    kn = E["knobs.obj"]
    kn.move_part(find(kn.o, 532965, 114))                                           # cap

    inn = E["cockpit_INN.obj"]
    clicks = find(inn.o, 29019, 1020)
    inn.move_vertices(island(inn.o, clicks, 10, (0.2191, 0.1071), (0.2397, 0.1267)))

    # --- knob ---------------------------------------------------------------
    knob, radius, size = stl_knob(model)
    text = labels(radius)
    (k0, kc), (l0, lc) = append_geometry(kn.lines, [knob, text])
    marker = next(i for i, s in enumerate(kn.lines) if s.split() == ["TRIS", "223401", "189"])
    end = next(i for i in range(marker, len(kn.lines)) if kn.lines[i].strip() == "ANIM_end")
    pivot = "\t".join(f"{c:.6f}" for c in KNOB_C)
    axis = "\t".join(f"{c:.6f}" for c in N)
    kn.lines[end + 1:end + 1] = [
        "ANIM_begin", SHOW, f"\tTRIS\t{l0} {lc}",
        "\tANIM_begin", f"\tANIM_trans\t{pivot}\t{pivot}",
        f"\tANIM_rotate_begin\t{axis}\tAirbusFBW/ROWROPSwitch",
        "\tANIM_rotate_key\t0\t0",
        f"\tANIM_rotate_key\t1\t{-(DRY_ANGLE - WET_ANGLE):.1f}",
        "\tANIM_rotate_end", f"\t\tTRIS\t{k0} {kc}", "\tANIM_end", "ANIM_end"]

    hit = Mesh(tuple(KNOB_C))
    s, h = radius + 0.0025, float(size[2]) * 0.7
    corners = ((-s, -s, h), (s, -s, h), (s, s, h), (-s, s, h))
    hit.quad(*corners, "dark", (0, 0, 1))
    hit.quad(*corners, "dark", (0, 0, -1))
    ((h0, hc),) = append_geometry(inn.lines, [hit])
    last = max(i for i, s_ in enumerate(inn.lines) if s_.strip() == "ANIM_end")
    inn.lines[last + 1:last + 1] = [
        "ANIM_begin", SHOW,
        "\tATTR_manip_toggle\thand\t1\t0\tAirbusFBW/ROWROPSwitch\tROW/ROP SEL: WET / DRY",
        "\tATTR_draw_disable", f"\tTRIS\t{h0} {hc}", "\tATTR_draw_enable",
        "\tATTR_manip_none", "ANIM_end"]

    for f, ed in E.items():
        write(os.path.join(dst, f), ed.lines, ed.nl)
        print(f"{f:16s} moved vertices: {len(ed.moved)}")
    print("knob size mm (w, h, depth):", np.round(size * 1000, 1).tolist())


if __name__ == "__main__":
    build(sys.argv[1], sys.argv[2], sys.argv[3])
