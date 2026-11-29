"""Writes files/patches/*.rrp and files/manifest.json from original + modified files.
Format: b"RRP1", u32 count, then per operation: u32 offset in ORIGINAL, u32 old length,
u32 new length, new bytes. Only changed data is stored."""
import difflib
import hashlib
import json
import os
import struct
import sys

mod = sys.argv[2]   # work folder with AirbusFBW_A320_XP11.xpl.original/.patched and knob\original, knob\patched
out = sys.argv[1]
os.makedirs(os.path.join(out, "files", "patches"), exist_ok=True)

XPL = "plugins\\AirbusFBW_A320_XP11\\win_x64\\AirbusFBW_A320_XP11.xpl"
entries = [("core", XPL, os.path.join(mod, "AirbusFBW_A320_XP11.xpl.original"),
            os.path.join(mod, "AirbusFBW_A320_XP11.xpl.patched"))]
for name, rel in (("knobs.obj", "objects\\knobs.obj"), ("cockpit_INN.obj", "cockpit_INN.obj"),
                  ("panels_main.obj", "objects\\panels_main.obj"), ("lamps.obj", "objects\\lamps.obj"),
                  ("walls_top.obj", "objects\\walls_top.obj")):
    entries.append(("knob", rel, os.path.join(mod, "knob", "original", name),
                    os.path.join(mod, "knob", "patched", name)))


def byte_ops(a, b):
    assert len(a) == len(b)
    ops, i = [], 0
    while i < len(a):
        if a[i] == b[i]:
            i += 1
            continue
        j = i
        while j < len(a) and a[j] != b[j]:
            j += 1
        ops.append((i, j - i, b[i:j]))
        i = j
    return ops


def line_ops(a, b):
    la, lb = a.splitlines(keepends=True), b.splitlines(keepends=True)
    starts = [0]
    for line in la:
        starts.append(starts[-1] + len(line))
    ops = []
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, la, lb).get_opcodes():
        if tag != "equal":
            ops.append((starts[i1], starts[i2] - starts[i1], b"".join(lb[j1:j2])))
    return ops


def apply(a, ops):
    result, pos = bytearray(), 0
    for off, old, new in ops:
        assert off >= pos
        result += a[pos:off] + new
        pos = off + old
    return bytes(result + a[pos:])


manifest = []
for group, rel, orig, new in entries:
    a, b = open(orig, "rb").read(), open(new, "rb").read()
    ops = byte_ops(a, b) if group == "core" else line_ops(a, b)
    assert apply(a, ops) == b
    patch = os.path.basename(rel) + ".rrp"
    blob = b"RRP1" + struct.pack("<I", len(ops)) + b"".join(
        struct.pack("<III", o, n, len(d)) + d for o, n, d in ops)
    open(os.path.join(out, "files", "patches", patch), "wb").write(blob)
    manifest.append({"group": group, "path": rel, "patch": patch,
                     "original": hashlib.sha256(a).hexdigest().upper(),
                     "patched": hashlib.sha256(b).hexdigest().upper()})
    removed = sum(n for _, n, _ in ops)
    print(f"{os.path.basename(rel):28s} ops={len(ops):5d} patch={len(blob):>9,d} B  "
          f"replaced={removed:>7,d} B of original={len(a):>11,d} B")
json.dump({"version": "1.0.0-beta", "files": manifest},
          open(os.path.join(out, "files", "manifest.json"), "w"), indent=2)
