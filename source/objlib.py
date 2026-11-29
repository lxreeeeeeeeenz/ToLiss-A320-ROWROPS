"""Minimal X-Plane OBJ8 reader: geometry plus each TRIS with its enclosing state."""


class Obj:
    def __init__(self, path):
        self.path = path
        self.lines = open(path, encoding="latin1").read().splitlines()
        self.vt, self.idx, self.tris, self.header = [], [], [], []
        stack, manip = [], None
        for n, raw in enumerate(self.lines, 1):
            p = raw.split()
            if not p:
                continue
            k = p[0]
            if k == "VT":
                self.vt.append(tuple(map(float, p[1:9])))
            elif k in ("IDX10", "IDX"):
                self.idx.extend(map(int, p[1:]))
            elif k.startswith("TEXTURE") or k.startswith("POINT_COUNTS"):
                self.header.append(raw)
            elif k == "ANIM_begin":
                stack.append([])
            elif k == "ANIM_end":
                stack.pop()
            elif k.startswith("ANIM_"):
                if stack:
                    stack[-1].append((n, " ".join(p)))
            elif k.startswith("ATTR_manip"):
                if k != "ATTR_manip_wheel":
                    manip = (n, " ".join(p))
            elif k == "TRIS":
                self.tris.append(dict(line=n, start=int(p[1]), count=int(p[2]),
                                      anim=[a for lvl in stack for a in lvl], manip=manip))

    def verts(self, start, count):
        return [self.vt[i] for i in self.idx[start:start + count]]

    def bbox(self, start, count):
        v = self.verts(start, count)
        lo = [min(a[i] for a in v) for i in range(3)]
        hi = [max(a[i] for a in v) for i in range(3)]
        return lo, hi

    @staticmethod
    def fmt(box):
        lo, hi = box
        return "x[%.4f %.4f] y[%.4f %.4f] z[%.4f %.4f]" % (lo[0], hi[0], lo[1], hi[1], lo[2], hi[2])
