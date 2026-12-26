#!/usr/bin/env python3
"""Edit structures of an XFS image by the byte offsets a record names: python3 ed.py IMG 'STATEMENTS' (inside WSL; xfsprogs 7.3.0 for paths).
STATEMENTS is Python over the objects below; each .w() prints old and new bytes; the CRC of every touched object is recomputed at the end (v5) unless
stale=1 was given. Exits non-zero when a write changes nothing (unless same=1).
I('/f'|ino, meta=0) inode; .D data fork, .A attr fork (offsets); .rec(n, 'A'|'D') = offset of extent record n; .get(off, size)
agi(k) agf(k) agfl(k) sb(k)  short(ag, agbno) long(fsb) da(fsb) raw(fsb) dq(fsb, slot)  leaf(inode, n, level=0)  abmap(inode, fileblock)
pk(off, fsb, n, flag=0) = (l0, l1);  up(l0, l1) = (off, fsb, n, flag)"""
import re, struct, subprocess, sys
X = "/opt/corpus/tools/xfsprogs-7.3.0/sbin/xfs_db"
T = []
for n in range(256):
    for _ in range(8):
        n = (n >> 1) ^ (0x82F63B78 if n & 1 else 0)
    T.append(n)
img = sys.argv[1]
F = open(img, "r+b")


def rd(p, n):
    F.seek(p)
    return F.read(n)


S = rd(0, 512)
u32 = lambda o: struct.unpack(">I", S[o:o + 4])[0]
bs, agblocks, agcount = u32(4), u32(84), u32(88)
dblocks, rblocks, rextents = (struct.unpack(">Q", S[o:o + 8])[0] for o in (8, 16, 24))
rootino, rbmino, rsumino = (struct.unpack(">Q", S[o:o + 8])[0] for o in (56, 64, 72))
rextsize, sect, isz = u32(80), struct.unpack(">H", S[102:104])[0], struct.unpack(">H", S[104:106])[0]
v5 = (struct.unpack(">H", S[100:102])[0] & 15) == 5
inoplog, agblog = S[123], S[124]
DIRTY = {}


class O:
    def __init__(s, name, pos, size, crc):
        s.name, s.pos, s.size, s.crc = name, pos, size, crc

    def get(s, off, size):
        return int.from_bytes(rd(s.pos + off, size), "big")

    def w(s, off, size, v, stale=0, same=0):
        old = rd(s.pos + off, size)
        new = v if isinstance(v, bytes) else v.to_bytes(size, "big")
        if old == new and not same:
            sys.exit(f"NO CHANGE: {s.name} {off}:{size} is already {old.hex()}")
        F.seek(s.pos + off)
        F.write(new)
        print(f"{s.name} (image byte {s.pos}) {off}:{size} {old.hex()} -> {new.hex()}")
        if not stale:
            DIRTY[s.pos] = s

    def fix(s):
        if not v5 or s.crc is None:
            return
        b = bytearray(rd(s.pos, s.size))
        b[s.crc:s.crc + 4] = bytes(4)
        c = 0xFFFFFFFF
        for x in b:
            c = T[(c ^ x) & 255] ^ (c >> 8)
        F.seek(s.pos + s.crc)
        F.write(struct.pack("<I", c ^ 0xFFFFFFFF))
        print(f"{s.name}: CRC recomputed")


fpos = lambda fsb: ((fsb >> agblog) * agblocks + (fsb & ((1 << agblog) - 1))) * bs
fsbno = lambda ag, b: (ag << agblog) + b


def I(p, meta=0):
    if isinstance(p, str):
        o = subprocess.run([X, "-r", "-c", f"path {'-m ' if meta else ''}{p}", "-c", "inode", "-f", img], stdout=-1, stderr=-2, text=True).stdout
        m = re.search(r"current inode number is (\d+)", o)
        if not m:
            sys.exit(f"no {p}: {o[-300:]}")
        n = int(m[1])
    else:
        n = p
    ag, a = n >> (agblog + inoplog), n & ((1 << (agblog + inoplog)) - 1)
    i = O(f"inode {n} {p}", (ag * agblocks + (a >> inoplog)) * bs + (a & ((1 << inoplog) - 1)) * isz, isz, 100)
    i.ino, i.agino, i.ag = n, a, ag
    if i.get(0, 2) != 0x494E:
        sys.exit(f"inode {n}: no magic")
    i.D = 176 if i.get(4, 1) == 3 else 100
    i.A = i.D + i.get(82, 1) * 8
    i.rec = lambda k, f="D": (i.D if f == "D" else i.A) + 16 * k
    i.big = v5 and i.get(120, 8) >> 4 & 1
    i.nx = i.get(24, 8) if i.big else i.get(76, 4)
    return i


agi = lambda k: O(f"AGI {k}", k * agblocks * bs + 2 * sect, sect, 312)
agf = lambda k: O(f"AGF {k}", k * agblocks * bs + sect, sect, 216)
agfl = lambda k: O(f"AGFL {k}", k * agblocks * bs + 3 * sect, sect, 32)
sb = lambda k: O(f"SB {k}", k * agblocks * bs, sect, 224)
short = lambda ag, b: O(f"AG {ag} block {b}", (ag * agblocks + b) * bs, bs, 52)
long = lambda f: O(f"fsblock {f}", fpos(f), bs, 64)
da = lambda f: O(f"da fsblock {f}", fpos(f), bs, 12)
raw = lambda f: O(f"raw fsblock {f}", fpos(f), bs, None)
dq = lambda f, s: O(f"dquot {s} of fsblock {f}", fpos(f) + 136 * s, 136, 108)


def up(l0, l1):
    v = (l0 << 64) | l1
    return (v >> 73) & ((1 << 54) - 1), (v >> 21) & ((1 << 52) - 1), v & 0x1FFFFF, v >> 127


def pk(off, fsb, n, fl=0):
    v = fl << 127 | off << 73 | fsb << 21 | n
    return v >> 64, v & ((1 << 64) - 1)


def recs(i, f="D"):
    n = i.nx if f == "D" else (i.get(76, 4) if i.big else i.get(80, 2))
    if i.get(5 if f == "D" else 83, 1) == 2:
        return [up(i.get(i.rec(k, f), 8), i.get(i.rec(k, f) + 8, 8)) for k in range(n)]
    h, r = 72 if v5 else 24, []
    for b in level(i, 0):
        r += [up(b.get(h + 16 * k, 8), b.get(h + 16 * k + 8, 8)) for k in range(b.get(6, 2))]
    return r


def level(i, want):
    lv, nr = i.get(i.D, 2), i.get(i.D + 2, 2)
    room = (i.A if i.A > i.D else isz) - i.D
    mx = (room - 4) // 16
    ptrs = [i.get(i.D + 4 + mx * 8 + 8 * k, 8) for k in range(nr)]
    h = 72 if v5 else 24
    while True:
        lv -= 1
        bl = [long(p) for p in ptrs]
        for b, p in zip(bl, ptrs):
            b.fsb = p
        if lv == want:
            return bl
        m = (bs - h) // 16
        ptrs = [b.get(h + m * 8 + 8 * k, 8) for b in bl for k in range(b.get(6, 2))]


def leaf(i, n, lev=0):
    b = level(i, lev)
    print(f"level {lev} of {i.name}: {len(b)} blocks, numrecs {[x.get(6, 2) for x in b][:30]}")
    return b[n]


def abmap(i, fb, f="A"):
    for o, s, n, _ in recs(i, f):
        if o <= fb < o + n:
            return s + fb - o
    sys.exit(f"{i.name}: file block {fb} not mapped")


def freeb(ag):
    """Records (agbno, len) of the bnobt root leaf of an AG."""
    r = short(ag, agf(ag).get(16, 4))
    h = 56 if v5 else 16
    assert r.get(4, 2) == 0
    return [(r.get(h + 8 * k, 4), r.get(h + 8 * k + 4, 4)) for k in range(r.get(6, 2))]


exec(sys.argv[2])
for o in DIRTY.values():
    o.fix()
F.close()
