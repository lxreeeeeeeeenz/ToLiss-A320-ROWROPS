"""Enable ROW/ROPS in ToLiss A320neo V1.2.1 (build 1659), win_x64 only.
usage: patch_rowrops.py <original.xpl> <output.xpl>
Refuses any input other than the exact build it was written for."""
import hashlib
import struct
import sys

ORIG_SHA_PREFIX = "132c2c36231d3836"

HAS_ROPS = 0x694674   # gAFBWiHasROPSROW  -> AirbusFBW/HasROWROPS
ISCS_SEL = 0x63AB54   # gAFBWiROWROPSSel  -> ISCS "HAS ROW/ROPS" (default 1)
LIVERY = 0x207CB15    # parsed livery.tlscfg has_RwyOverrunProt byte
GATE = 0x6952B0       # pointer tested at b9ea9 before parsing

TEXT_VA, TEXT_VSIZE, TEXT_RAW, TEXT_RAWSIZE = 0x1000, 0x5458A0, 0x400, 0x545A00
CAVE = 0x5468B0       # zero slack after .text


def off(rva):
    return TEXT_RAW + rva - TEXT_VA


class Asm:
    def __init__(self, base):
        self.base, self.b, self.labels, self.fix = base, bytearray(), {}, []

    def here(self):
        return self.base + len(self.b)

    def rip(self, opcode, target, imm=b""):
        """opcode+modrm, then disp32 relative to the end of the instruction."""
        end = self.here() + len(opcode) + 4 + len(imm)
        self.b += opcode + struct.pack("<i", target - end) + imm

    def short(self, opcode, label):
        self.b += bytes([opcode, 0])
        self.fix.append((len(self.b) - 1, label))

    def label(self, name):
        self.labels[name] = len(self.b)

    def done(self):
        for pos, name in self.fix:
            self.b[pos] = self.labels[name] - (pos + 1)
        return bytes(self.b)


def jmp(src, dst, size):
    return b"\xE9" + struct.pack("<i", dst - (src + 5)) + b"\x90" * (size - 5)


def build_caves():
    # Cave 1 replaces "mov [HasROPS], edi" (edi == 0). Same rule as the A339.
    # Uses no registers; the flags it changes are overwritten by the later cmp.
    a = Asm(CAVE)
    a.rip(b"\x83\x3D", ISCS_SEL, b"\x02")          # cmp dword [sel], 2
    a.short(0x74, "on")                            # je on
    a.rip(b"\x83\x3D", ISCS_SEL, b"\x01")          # cmp dword [sel], 1
    a.short(0x75, "off")                           # jne off
    a.rip(b"\x80\x3D", LIVERY, b"\x00")            # cmp byte [livery], 0
    a.short(0x74, "off")                           # je off
    a.label("on")
    a.rip(b"\xC7\x05", HAS_ROPS, struct.pack("<I", 1))
    a.b += jmp(a.here(), 0xBA16A, 5)
    a.label("off")
    a.rip(b"\x89\x3D", HAS_ROPS)                   # original instruction
    a.b += jmp(a.here(), 0xBA16A, 5)
    cave1 = a.done()

    # Cave 2 runs before the livery parser, so a livery without a config file
    # cannot inherit YES from the previous one. This function is also called
    # repeatedly with r14b == 0 ("livery unchanged"), and then the parser returns
    # its cache without re-reading the file. So clear only when r14b != 0.
    c2 = (CAVE + len(cave1) + 15) & ~15
    b = Asm(c2)
    b.b += bytes.fromhex("4584f6")                 # test r14b, r14b
    b.short(0x74, "keep")                          # je keep
    b.rip(b"\xC6\x05", LIVERY, b"\x00")            # mov byte [livery], 0
    b.label("keep")
    b.b += bytes.fromhex("897c2434897c2438")       # displaced instructions
    # Redo the compare from b9ea9: the je at b9ec7 depends on its flags.
    b.rip(b"\x48\x39\x3D", GATE)                   # cmp qword [gate], rdi
    b.b += jmp(b.here(), 0xB9EC7, 5)
    return cave1, c2, b.done()


# ISCS "HAS ROW/ROPS" menu (NO / AUTO / YES). The plugin only builds it inside
# the aircraft type 3 block, which never runs here (type is always 1). Run just
# that box's own code on A319/A320, at a free row.
AC_TYPE = 0x63ACF0
BOX_START, BOX_END, BOX_REJOIN = 0x437854, 0x437931, 0x437BAA
CAVE3 = 0x546920


def build_iscs():
    c = Asm(CAVE3)
    c.rip(b"\x83\x3D", AC_TYPE, b"\x02")           # cmp dword [type], 2
    c.short(0x7D, "skip")                          # jge skip (row 424 is used)
    c.b += b"\x33\xDB"                             # xor ebx, ebx
    c.b += jmp(c.here(), BOX_START, 5)
    c.label("skip")
    c.b += jmp(c.here(), BOX_REJOIN, 5)
    cave3 = c.done()

    hooks = {
        # "jne 437bb1" (type != 3) now goes through cave 3
        0x437770: (bytes.fromhex("0f853b040000"),
                   b"\x0F\x85" + struct.pack("<i", CAVE3 - (0x437770 + 6))),
        # after the box is added to the page, rejoin (the cmp there is redone)
        BOX_END: (bytes.fromhex("b980010000"), jmp(BOX_END, BOX_REJOIN, 5)),
        # row: y=325 (taken on A320) -> y=424
        0x437903: (bytes.fromhex("41b945010000"), bytes.fromhex("41b9a8010000")),
    }
    return cave3, hooks


def main(src, dst):
    data = bytearray(open(src, "rb").read())
    sha = hashlib.sha256(data).hexdigest()
    if not sha.startswith(ORIG_SHA_PREFIX):
        sys.exit(f"REFUSED: unexpected input sha256 {sha}")

    cave1, c2, cave2 = build_caves()
    hooks = {
        0xBA164: (bytes.fromhex("893d0aa55d00"), jmp(0xBA164, CAVE, 6)),
        0xB9EBF: (bytes.fromhex("897c2434897c2438"), jmp(0xB9EBF, c2, 8)),
    }
    cave3, iscs_hooks = build_iscs()
    hooks.update(iscs_hooks)
    for rva, (old, new) in hooks.items():
        o = off(rva)
        assert data[o:o + len(old)] == old, f"bytes differ at {rva:x}"
        assert len(old) == len(new)
        data[o:o + len(new)] = new
    assert c2 + len(cave2) <= CAVE3
    for rva, code in ((CAVE, cave1), (c2, cave2), (CAVE3, cave3)):
        o = off(rva)
        assert rva + len(code) <= TEXT_VA + TEXT_RAWSIZE
        assert not any(data[o:o + len(code)]), "cave not empty"
        data[o:o + len(code)] = code

    # ND runway condition labels: "WET-5" -> "WET", "DRY-6" -> "DRY".
    for old, new in ((b"WET-5\x00", b"WET\x00\x00\x00"), (b"DRY-6\x00", b"DRY\x00\x00\x00")):
        assert data.count(old) == 1, old
        o = data.find(old)
        data[o:o + len(old)] = new

    # Grow .text VirtualSize over the slack used by the caves.
    pe = struct.unpack_from("<I", data, 0x3C)[0]
    sec = pe + 24 + struct.unpack_from("<H", data, pe + 20)[0]
    assert data[sec:sec + 5] == b".text"
    assert struct.unpack_from("<I", data, sec + 8)[0] == TEXT_VSIZE
    struct.pack_into("<I", data, sec + 8, TEXT_RAWSIZE)

    open(dst, "wb").write(data)
    print("cave1", hex(CAVE), len(cave1), "cave2", hex(c2), len(cave2))
    print("patched sha256", hashlib.sha256(data).hexdigest())


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
