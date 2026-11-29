"""Add a ROW/ROP SEL knob to the ToLiss A320 cockpit.
usage: build_knob.py <knobs.obj.original> <cockpit_INN.obj.original> <out_dir>
knobs.obj      gets the visible knob and its labels (drawn as geometry).
cockpit_INN.obj gets an invisible click area (only this object takes clicks).
Everything is hidden while AirbusFBW/HasROWROPS is 0."""
import math
import os
import sys

# Panel plane at the free spot between A/SKID and TERR ON ND (from panels_main.obj)
CENTRE = (0.2285, 0.1462, -4.61648)
R = (1.0, 0.0, 0.0)             # panel right
U = (0.0, 0.9512, -0.3087)      # panel up
N = (0.0, 0.3087, 0.9512)       # out of the panel, towards the pilot

# solid, unlit patches of knobs.png
UV = {"white": (0.720703, 0.537109), "grey": (0.076172, 0.548828),
      "dark": (0.873047, 0.490234)}

WET_ANGLE, DRY_ANGLE = 0.0, 105.0     # degrees clockwise from 12 o'clock
SHOW = "ANIM_hide\t-0.5\t0.5\tAirbusFBW/HasROWROPS"


def add(*v):
    return tuple(sum(c) for c in zip(*v))


def mul(v, s):
    return tuple(c * s for c in v)


def local(x, y, h):
    """panel coordinates (right, up, height) in metres -> offset from CENTRE."""
    return add(mul(R, x), mul(U, y), mul(N, h))


class Mesh:
    def __init__(self, origin):
        self.origin, self.vt, self.idx = origin, [], []

    def tri(self, pts, colour, normal):
        """pts are (x, y, h). Winding is fixed so the face points along normal."""
        w = [local(*p) for p in pts]
        nw = local(*normal)
        length = math.sqrt(sum(c * c for c in nw))
        nw = mul(nw, 1 / length)
        a = [w[1][i] - w[0][i] for i in range(3)]
        b = [w[2][i] - w[0][i] for i in range(3)]
        cross = (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2],
                 a[0] * b[1] - a[1] * b[0])
        # X-Plane treats clockwise triangles (seen from the front) as front faces
        order = [0, 1, 2] if sum(cross[i] * nw[i] for i in range(3)) < 0 else [0, 2, 1]
        u0, v0 = UV[colour]
        for k, i in enumerate(order):
            du, dv = ((0, 0), (0.0006, 0), (0, 0.0006))[k]   # non-degenerate UVs
            p = add(self.origin, w[i])
            self.idx.append(len(self.vt))
            self.vt.append((*p, *nw, u0 + du, v0 + dv))

    def quad(self, a, b, c, d, colour, normal):
        self.tri((a, b, c), colour, normal)
        self.tri((a, c, d), colour, normal)

    def disc(self, radius0, radius1, h0, h1, colour, seg=28, cap=True):
        for i in range(seg):
            t0, t1 = 2 * math.pi * i / seg, 2 * math.pi * (i + 1) / seg
            c0, s0, c1, s1 = math.cos(t0), math.sin(t0), math.cos(t1), math.sin(t1)
            tm = (t0 + t1) / 2
            self.quad((radius0 * c0, radius0 * s0, h0), (radius0 * c1, radius0 * s1, h0),
                      (radius1 * c1, radius1 * s1, h1), (radius1 * c0, radius1 * s0, h1),
                      colour, (math.cos(tm), math.sin(tm), 0.3))
            if cap:
                self.tri(((0, 0, h1), (radius1 * c0, radius1 * s0, h1),
                          (radius1 * c1, radius1 * s1, h1)), colour, (0, 0, 1))

    def bar(self, angle, r0, r1, half_w, h0, h1, colour):
        """raised bar pointing at 'angle' (clockwise from up)."""
        t = math.radians(angle)
        d, s = (math.sin(t), math.cos(t)), (math.cos(t), -math.sin(t))

        def p(r, side, h):
            return (d[0] * r + s[0] * side * half_w, d[1] * r + s[1] * side * half_w, h)
        self.quad(p(r0, -1, h1), p(r0, 1, h1), p(r1, 1, h1), p(r1, -1, h1), colour, (0, 0, 1))
        for side in (-1, 1):
            self.quad(p(r0, side, h0), p(r1, side, h0), p(r1, side, h1), p(r0, side, h1),
                      colour, (s[0] * side, s[1] * side, 0))
        for r, sign in ((r0, -1), (r1, 1)):
            self.quad(p(r, -1, h0), p(r, 1, h0), p(r, 1, h1), p(r, -1, h1),
                      colour, (d[0] * sign, d[1] * sign, 0))

    def stroke(self, a, b, width, h, colour="white"):
        dx, dy = b[0] - a[0], b[1] - a[1]
        length = math.hypot(dx, dy)
        ex, ey = dx / length * width / 2, dy / length * width / 2
        self.quad((a[0] - ex - ey, a[1] - ey + ex, h), (b[0] + ex - ey, b[1] + ey + ex, h),
                  (b[0] + ex + ey, b[1] + ey - ex, h), (a[0] - ex + ey, a[1] - ey - ex, h),
                  colour, (0, 0, 1))


# stroke font on a 4 x 6 grid
FONT = {
    "R": [[(0, 0), (0, 6), (3, 6), (4, 5), (4, 4), (3, 3), (0, 3)], [(2, 3), (4, 0)]],
    "O": [[(1, 0), (0, 1), (0, 5), (1, 6), (3, 6), (4, 5), (4, 1), (3, 0), (1, 0)]],
    "W": [[(0, 6), (1, 0), (2, 4), (3, 0), (4, 6)]],
    "/": [[(0, 0), (4, 6)]],
    "P": [[(0, 0), (0, 6), (3, 6), (4, 5), (4, 4), (3, 3), (0, 3)]],
    "E": [[(4, 6), (0, 6), (0, 0), (4, 0)], [(0, 3), (3, 3)]],
    "T": [[(0, 6), (4, 6)], [(2, 6), (2, 0)]],
    "D": [[(0, 0), (0, 6), (2, 6), (4, 4), (4, 2), (2, 0), (0, 0)]],
    "Y": [[(0, 6), (2, 3), (4, 6)], [(2, 3), (2, 0)]],
}


def text_width(text, height):
    return len(text) * height * 0.9 - height * 0.23


def draw_text(mesh, text, x, y, height):
    """x, y = lower left corner in panel metres."""
    unit = height / 6
    for ch in text:
        for line in FONT[ch]:
            for a, b in zip(line, line[1:]):
                mesh.stroke((x + a[0] * unit, y + a[1] * unit),
                            (x + b[0] * unit, y + b[1] * unit), height * 0.17, 0.00035)
        x += height * 0.9


def build_visual():
    knob = Mesh((0.0, 0.0, 0.0))             # rotates: coordinates relative to pivot
    knob.disc(0.0080, 0.0078, 0.0000, 0.0030, "grey")
    knob.disc(0.0064, 0.0058, 0.0030, 0.0075, "grey")
    knob.bar(WET_ANGLE, -0.0060, 0.0082, 0.0022, 0.0075, 0.0118, "white")
    knob.bar(WET_ANGLE, 0.0010, 0.0080, 0.00035, 0.0118, 0.01195, "dark")

    labels = Mesh(CENTRE)                    # fixed to the panel
    title_h, small_h = 0.0031, 0.0027
    draw_text(labels, "ROW/ROP", -text_width("ROW/ROP", title_h) / 2, 0.0128, title_h)
    for angle, word in ((WET_ANGLE, "WET"), (DRY_ANGLE, "DRY")):
        t = math.radians(angle)
        labels.stroke((0.0090 * math.sin(t), 0.0090 * math.cos(t)),
                      (0.0108 * math.sin(t), 0.0108 * math.cos(t)), 0.00045, 0.00035)
        draw_text(labels, word, 0.0117 * math.sin(t),
                  0.0117 * math.cos(t) - small_h / 2, small_h)
    return knob, labels


def vt_line(v):
    return "VT\t" + "\t".join(f"{c:.8f}" for c in v)


def append_geometry(lines, meshes):
    """append vertices/indices, fix POINT_COUNTS; returns [(first_index, count)]."""
    pc = next(i for i, s in enumerate(lines) if s.startswith("POINT_COUNTS"))
    _, nvt, nline, nlite, nidx = lines[pc].split()
    nvt, nidx = int(nvt), int(nidx)
    vts, idxs, ranges = [], [], []
    for m in meshes:
        base = nvt + len(vts)
        ranges.append((nidx + len(idxs), len(m.idx)))
        vts += [vt_line(v) for v in m.vt]
        idxs += [base + i for i in m.idx]
    lines[pc] = f"POINT_COUNTS\t{nvt + len(vts)}\t{nline}\t{nlite}\t{nidx + len(idxs)}"
    idx_lines = [f"IDX\t{i}" for i in idxs]
    last_vt = max(i for i, s in enumerate(lines) if s.startswith("VT"))
    lines[last_vt + 1:last_vt + 1] = vts
    last_idx = max(i for i, s in enumerate(lines) if s.startswith("IDX"))
    lines[last_idx + 1:last_idx + 1] = idx_lines
    return ranges


def read(path):
    raw = open(path, "rb").read()
    nl = "\r\n" if b"\r\n" in raw else "\n"
    return raw.decode("latin1").split(nl), nl


def write(path, lines, nl):
    open(path, "wb").write(nl.join(lines).encode("latin1"))


def patch_knobs(src, dst):
    lines, nl = read(src)
    knob, labels = build_visual()
    (k0, kn), (l0, ln) = append_geometry(lines, [knob, labels])
    # insert right after the clock RUN/STP knob block, inheriting its draw state
    marker = next(i for i, s in enumerate(lines) if s.split() == ["TRIS", "223401", "189"])
    end = next(i for i in range(marker, len(lines)) if lines[i].strip() == "ANIM_end")
    pivot = "\t".join(f"{c:.6f}" for c in CENTRE)
    axis = "\t".join(f"{c:.6f}" for c in N)
    # positive rotation is anticlockwise seen from the pilot, so DRY is negative
    block = ["ANIM_begin", SHOW, f"\tTRIS\t{l0} {ln}",
             "\tANIM_begin", f"\tANIM_trans\t{pivot}\t{pivot}",
             f"\tANIM_rotate_begin\t{axis}\tAirbusFBW/ROWROPSwitch",
             "\tANIM_rotate_key\t0\t0",
             f"\tANIM_rotate_key\t1\t{-(DRY_ANGLE - WET_ANGLE):.1f}",
             "\tANIM_rotate_end", f"\t\tTRIS\t{k0} {kn}", "\tANIM_end", "ANIM_end"]
    lines[end + 1:end + 1] = block
    write(dst, lines, nl)
    return knob, labels


def patch_clicks(src, dst):
    lines, nl = read(src)
    hit = Mesh(CENTRE)
    s, h = 0.012, 0.009
    corners = ((-s, -s, h), (s, -s, h), (s, s, h), (-s, s, h))
    hit.quad(*corners, "dark", (0, 0, 1))
    hit.quad(*corners, "dark", (0, 0, -1))   # double sided
    ((h0, hn),) = append_geometry(lines, [hit])
    last = max(i for i, s_ in enumerate(lines) if s_.strip() == "ANIM_end")
    block = ["ANIM_begin", SHOW,
             "\tATTR_manip_toggle\thand\t1\t0\tAirbusFBW/ROWROPSwitch\tROW/ROP SEL: WET / DRY",
             "\tATTR_draw_disable", f"\tTRIS\t{h0} {hn}", "\tATTR_draw_enable",
             "\tATTR_manip_none", "ANIM_end"]
    lines[last + 1:last + 1] = block
    write(dst, lines, nl)


if __name__ == "__main__":
    knobs_src, inn_src, out = sys.argv[1:4]
    patch_knobs(knobs_src, os.path.join(out, "knobs.obj"))
    patch_clicks(inn_src, os.path.join(out, "cockpit_INN.obj"))
    print("built")
