"""OBJ8 transform chain evaluation (rest pose: animated values taken at the key nearest dataref = 0)."""
import numpy as np


def rot(axis, deg):
    k = np.array(axis, float)
    k = k / np.linalg.norm(k)
    t = np.radians(deg)
    K = np.array([[0, -k[2], k[1]], [k[2], 0, -k[0]], [-k[1], k[0], 0]])
    return np.eye(3) + np.sin(t) * K + (1 - np.cos(t)) * (K @ K)


def matrix(anim):
    """returns 4x4 object-from-local for a list of (line, 'ANIM_...') in file order."""
    M = np.eye(4)
    axis, rkeys, tkeys = None, [], None

    def T(v):
        m = np.eye(4)
        m[:3, 3] = v
        return m

    def Rm(a, d):
        m = np.eye(4)
        m[:3, :3] = rot(a, d)
        return m

    for _, s in anim:
        p = s.split()
        k = p[0]
        if k == "ANIM_trans":
            M = M @ T(list(map(float, p[1:4])))       # rest value = first key
        elif k == "ANIM_rotate":
            M = M @ Rm(list(map(float, p[1:4])), float(p[4]))
        elif k == "ANIM_rotate_begin":
            axis, rkeys = list(map(float, p[1:4])), []
        elif k == "ANIM_rotate_key":
            rkeys.append((float(p[1]), float(p[2])))
        elif k == "ANIM_rotate_end":
            if rkeys:
                M = M @ Rm(axis, min(rkeys, key=lambda a: abs(a[0]))[1])
        elif k == "ANIM_trans_begin":
            tkeys = []
        elif k == "ANIM_trans_key":
            tkeys.append((float(p[1]), list(map(float, p[2:5]))))
        elif k == "ANIM_trans_end":
            if tkeys:
                M = M @ T(min(tkeys, key=lambda a: abs(a[0]))[1])
    return M


def world(obj, t):
    """(Nx3 positions, Nx3 normals, Nx2 uv, vertex ids) of one TRIS record in object space."""
    ids = obj.idx[t["start"]:t["start"] + t["count"]]
    V = np.array([obj.vt[i] for i in ids])
    M = matrix(t["anim"])
    P = V[:, :3] @ M[:3, :3].T + M[:3, 3]
    return P, V[:, 3:6] @ M[:3, :3].T, V[:, 6:8], ids
