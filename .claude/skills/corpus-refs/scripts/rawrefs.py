"""The structures of ReFS volumes, 3.14 (Volume) and 1.2 (V1): ours, never a witness. The tally part and edit.py read through it.

  rawrefs.py show VOLUME.img [NAME...]      boot sector, superblock, checkpoints, roots, containers, folders; the rows of the named files and folders
  rawrefs.py check VOLUME.img               the pages of the tables, folders and records against the digest in the reference to them; not those of run tables

What is lost is taken from its copy, and `lost` names it: boot sector, superblock, newest checkpoint, first object or container table.
Layouts as in linux-refs fs/refs/refs_format.h and forefst docs/structures.
"""
import hashlib, os, struct, sys
def u16(b, o): return struct.unpack_from("<H", b, o)[0]
def u32(b, o): return struct.unpack_from("<I", b, o)[0]
def u64(b, o): return struct.unpack_from("<Q", b, o)[0]
def table(p):
    t = []
    for i in range(256):
        for _ in range(8): i = i >> 1 ^ (p if i & 1 else 0)
        t.append(i)
    return t
T32, T64 = table(0x82F63B78), table(0x9A6C9329AC4BC9B5)
def crc32c(b):
    c = 0xFFFFFFFF
    for x in b: c = T32[(c ^ x) & 255] ^ c >> 8
    return struct.pack("<I", c ^ 0xFFFFFFFF)
def crc64(b):
    c = 2**64 - 1
    for x in b: c = T64[(c ^ x) & 255] ^ c >> 8
    return struct.pack("<Q", c ^ (2**64 - 1))
DIGEST = {1: crc32c, 2: crc64, 4: lambda b: hashlib.sha256(b).digest()}
ROOTS = "objects allocM allocC schema parents objects2 blockref containers containers2 schema2 czindex integrity allocS".split()

class Row:
    def __init__(s, flags, key, value, at): s.flags, s.key, s.value, s.at = flags, key, value, at
class Node:
    """rows by the key index; `at` of a row is the place of its value inside the buffer"""
    def __init__(s, buf, off):
        s.buf, h = buf, off + u32(buf, off); s.h = h
        s.level, s.nf = buf[h + 12], buf[h + 13]; n, ks = u32(buf, h + 0x14), u32(buf, h + 0x10); s.rows = []; s.ro = (u32(buf, h), u32(buf, h + 4)); s.index = []
        s.schema = u32(buf, off + 12) if u32(buf, off) != 8 else None
        for i in range(n):
            e = u32(buf, h + ks + 4 * i); s.index.append(e); r = h + (e & 0xFFFF); f = u16(buf, r + 8)
            if f & 0x40 and not s.level: s.rows.append(Row(f, buf[r + 12:r + 24], buf[r:r + u16(buf, r + 10)], r)); continue
            k, kl, v, vl = u16(buf, r + 4), u16(buf, r + 6), u16(buf, r + 10), u32(buf, r + 12)
            s.rows.append(Row(f, buf[r + k:r + k + kl], buf[r + v:r + v + vl], r + v))

class Lost(Exception): pass
def boot_of(f, size):
    """(boot sector, where it was found); the copy in the last sector of the volume where sector 0 is no boot sector"""
    def at(o): f.seek(o); return f.read(512)
    b = at(0)
    if b[16:20] == b"FSRS": return b, "sector 0"
    for end in range(size >> 16 << 16, max(size - (1 << 28), 0), -65536):      # the volume ends up to a container before the partition does
        for sec in (512, 4096):
            c = at(end - sec)
            if c[16:20] == b"FSRS" and c[3:7] == b"ReFS": return c, "copy"
    raise Lost("no boot sector and no copy")
class Volume:
    def __init__(s, path, mode="rb"):
        s.f = open(path, mode); s.length = s.f.seek(0, 2); s.lost, s.bad_pages = [], []; s.boot, s.boot_from = boot_of(s.f, s.length); b = s.boot
        if s.boot_from != "sector 0": s.lost.append("boot")
        s.sec, s.cl = u32(b, 0x20), u32(b, 0x20) * u32(b, 0x24); s.size = u64(b, 0x18) * s.sec; s.end = s.size // s.cl
        s.page = max(16384, s.cl); s.per = s.page // s.cl; s.map = {}; s.supers = [s.at(x * s.cl, s.cl) for x in (0x1E, s.end - 3, s.end - 2)]
        if s.supers[0][:4] != b"SUPB": s.lost.append("superblock")
        s.sb = next((x for x in s.supers if x[:4] == b"SUPB"), None)
        if s.sb is None: raise Lost("no superblock")
        s.slots = [u64(s.sb, u32(s.sb, 0x70) + 8 * i) for i in range(u32(s.sb, 0x74))]; s.cks = [s.at(x * s.cl, s.cl) for x in s.slots]; s.torn = [i for i, c in enumerate(s.cks) if c[:4] == b"CHKP" and not s.whole(c)]; good = [i for i, c in enumerate(s.cks) if c[:4] == b"CHKP" and i not in s.torn]
        if not good: raise Lost("no checkpoint")
        if len(good) < len(s.cks): s.lost.append("checkpoint")
        s.best = max(good, key=lambda i: u64(s.cks[i], 0x60)); s.ck = s.cks[s.best]; s.roots = s.rootlist(s.ck)
        for one, two, nm in ((7, 8, "containers"), (0, 5, "objects")):
            use = one
            if not s.sound(s.roots[one], one == 7): s.lost.append(nm); use = two
            if one == 7:
                for r in s.walk(s.roots[use], True): s.map[u64(r.value, 0)] = (u64(r.value, len(r.value) - 16), u32(r.value, 0x18), r.value)
            else: s.object_root = s.roots[use]; s.objects = {u64(r.key, 8): r.value for r in s.walk(s.roots[use])}
    def sound(s, ref, real): return s.at((ref[0][0] if real else s.real(ref[0][0])) * s.cl, 4) == b"MSB+"
    @staticmethod
    def whole(c):
        """a checkpoint's checksum of itself"""
        try: o, l = u32(c, 0x58), u32(c, 0x5C); return DIGEST[c[o + 0x22]](c[:o] + bytes(l) + c[o + l:]) == c[o + 0x20 + c[o + 0x23]:][:u32(c, o + 0x24)]
        except (struct.error, IndexError, KeyError): return False
    def rootlist(s, c):
        n, o = u32(c, 0x90), 0x94
        if u32(c, 0x78) & 0x200: o = u32(c, 0x94)
        return [s.ref(c, u32(c, o + 4 * i)) for i in range(n)]
    def at(s, o, n): s.f.seek(o); return s.f.read(n)
    def ref(s, b, o):
        t, p, n = b[o + 0x22], b[o + 0x23], u32(b, o + 0x24); return [u64(b, o + 8 * i) for i in range(4)][:s.per], t, b[o + 0x20 + p:o + 0x20 + p + n]
    def real(s, l):
        if not s.map: return l
        c = next(iter(s.map.values()))[1]; m = s.map.get(l >> c.bit_length()); return m[0] + (l & c - 1) if m and l >> c.bit_length() else l
    def read(s, ref): return b"".join(s.at((l if ref in s.fixed() else s.real(l)) * s.cl, s.cl) for l in ref[0])
    def fixed(s): return [s.roots[i] for i in (7, 8, 12)] if hasattr(s, "roots") else []
    def node(s, ref, real=False):
        b = b"".join(s.at((l if real else s.real(l)) * s.cl, s.cl) for l in ref[0]); return Node(b, 0x50)
    def walk(s, ref, real=None, pages=None, path=()):
        real = ref in s.fixed() if real is None else real
        if not s.sound(ref, real): s.bad_pages.append((ref, path)); return
        n = s.node(ref, real)
        if pages is not None: pages.append((ref, real, n, path))
        for r in n.rows:
            if n.level: yield from s.walk(s.ref(r.value, 0), real, pages, path + (ref,))
            else: yield r
    def rows(s, oid):
        v = s.objects[oid]; return s.walk(s.objref(v))
    def objref(s, v): return s.ref(v, u32(v, 8) + 8)
    def embedded(s, value):
        n = Node(value, 0)
        for r in n.rows:
            if n.level: yield from s.walk(s.ref(r.value, 0))
            else: yield r
    def spans(s, m):
        """[(byte place, bytes)] of a packed container's ranges, in the order in which its data runs on"""
        v, k = m[2], u32(m[2], 0x4C); at = len(v) - 16 * k; return [(s.real(u64(v, at + 16 * i)) * s.cl, u64(v, at + 16 * i + 8) * s.cl) for i in range(k)]
    def packed_at(s, m, off):
        for a, n in s.spans(m):
            if off < n: return a + off
            off -= n
        raise Lost("behind the packed ranges")
    def packed_bytes(s, l, at, n):
        """n bytes of packed data from the place on, over the end of a range into the next one; l is a virtual cluster of the container"""
        c = next(iter(s.map.values()))[1]; out = b""; on = False
        for a, size in s.spans(s.map[l >> c.bit_length()]):
            if on: at = a
            elif not a <= at < a + size: continue
            on = True; k = min(n - len(out), a + size - at); out += s.at(at, k)
            if len(out) == n: break
        return out
    def unit(s, l):
        """(byte place, stored length, unit size, unit's first cluster among the packed ones, ours) of the packed unit that holds virtual cluster l; None for a cluster that lies there as it is"""
        c = next(iter(s.map.values()))[1]; cid, k = l >> c.bit_length(), l & c - 1; m = s.map.get(cid)
        if not m or not u32(m[2], 0x14) & 2: return None
        if not hasattr(s, "packing"): s.packing = {(u64(r.key, 0), u32(r.key, 8), u32(r.key, 12)): r.value for r in s.walk(s.roots[10])}
        bits = s.packing[cid, 0, 3][0x30:]; n = int.from_bytes(bits, "little")
        if not n >> k & 1: return None
        ours = (n & (1 << k) - 1).bit_count(); size = u32(m[2], 0x34); i = 0
        while (h := s.packing.get((cid, i, 7))) is not None:
            a, ln = u64(h, 0x10), u64(h, 0x18)
            if a <= ours * s.cl < a + ln:
                j = (ours * s.cl - a) // size; ends = [u32(h, 0x20)] + [u32(h, u32(h, 0x38) + 4 * q) for q in range(u32(h, 0x34))]
                return s.packed_at(m, ends[j]), ends[j + 1] - ends[j], size, (a + j * size) // s.cl, ours
            i += 1
        raise Lost("no packed unit for cluster %#x" % l)
def unlz4(b, size):
    out, i = bytearray(), 0
    while i < len(b):
        t = b[i]; i += 1; n = t >> 4
        if n == 15:
            while True:
                n += b[i]; i += 1
                if b[i - 1] != 255: break
        out += b[i:i + n]; i += n
        if i >= len(b) or len(out) >= size: break
        d = u16(b, i); i += 2; n = (t & 15) + 4
        if n == 19:
            while True:
                n += b[i]; i += 1
                if b[i - 1] != 255: break
        for _ in range(n): out.append(out[-d])
    return bytes(out)

K = 16384
class V1:
    def __init__(s, path):
        s.f = open(path, "rb"); s.length = s.f.seek(0, 2); s.boot, s.lost, s.bad_pages = s.at(0, 512), [], []; s.sec, s.cl = u32(s.boot, 32), u32(s.boot, 32) * u32(s.boot, 36); s.size = u64(s.boot, 24) * s.sec; s.sb = s.at(0x1E * K, K); s.slots = [u64(s.sb, u32(s.sb, 0x50) + 8 * i) for i in range(u32(s.sb, 0x54))]; s.cks = [s.at(x * K, K) for x in s.slots]
        s.best = max((0, 1), key=lambda i: u64(s.cks[i], 0x40)); c = s.cks[s.best]; s.roots = [u64(c, u32(c, 0x5C + 4 * i)) for i in range(u32(c, 0x58))]; s.objects = {u64(r.key, 8): r.value for r in s.walk(s.roots[0])}
    def at(s, o, n): s.f.seek(o); return s.f.read(n)
    def walk(s, b, pages=None):
        n = Node(s.at(b * K, K), 0x30)
        if pages is not None: pages.append((b, n))
        for r in n.rows:
            if n.level: yield from s.walk(u64(r.value, 0), pages)
            else: yield r
    def rows(s, o, pages=None): return s.walk(u64(s.objects[o], 0), pages)
    def emb(s, v):
        n = Node(v, 0)
        for r in n.rows:
            if n.level: yield from s.walk(u64(r.value, 0))
            else: yield r
def opened(path):
    with open(path, "rb") as f: b, _ = boot_of(f, f.seek(0, 2))
    return V1(path) if b[0x28] == 1 else Volume(path)

def hx(b, n=48): return b[:n].hex(" ", 4) + (" +%d" % (len(b) - n) if len(b) > n else "")
def name(k): return k[4:].decode("utf-16-le", "surrogatepass")
def extents(v, val, d="      "):
    n = Node(val, 0); print(f"{d}map: level {n.level} rows {len(n.rows)} node-flags {n.nf:#x} schema {n.schema and hex(n.schema)} alloc {u64(val,0x30)} size {u64(val,0x38)} valid {u64(val,0x40)} own {u64(val,0x48)} flags {u32(val,0x50):#x}")
    l = list(v.embedded(val))
    for r in l[:12]: print(f"{d}  vcn {u64(r.value,12)} x{u32(r.value,20)} -> {u64(r.value,0):#x} real {v.real(u64(r.value,0))} flags {u16(r.value,8):#x} {len(r.value)} {hx(r.value[24:],16)}")
    if len(l) > 12: print(f"{d}  ... {len(l)} runs")
    if not n.level: print(f"{d}  order in bytes: {[n.index.index(x) for x in sorted(n.index)][:16]}")
def show(v, names):
    b = v.boot; print(f"boot: {b[3:11]} {b[16:20]} sectors {u64(b,0x18)} x{v.sec} cluster {v.cl} version {b[0x28]}.{b[0x29]} sel {u16(b,0x2a)} flags {u32(b,0x2c):#x} container {u64(b,0x40):#x}; copy same: {v.at(v.size - v.sec, 512) == b}; file {os.fstat(v.f.fileno()).st_size} volume {v.size}")
    end = v.size // v.cl; print("superblocks:", [(hex(x), v.at(x * v.cl, 4), u64(v.at(x * v.cl, v.cl), 0x68)) for x in (0x1E, end - 2, end - 3)], "slots", [hex(x) for x in v.slots])
    for i, c in enumerate(v.cks): print(f"checkpoint {i}: {c[:4]} {u16(c,0x54)}.{u16(c,0x56)} clock {u64(c,0x60)} lsn {u64(c,0x70):#x} flags {u32(c,0x78):#x} area {u32(c,0x88):#x}+{u32(c,0x8c):#x} self {c[0xD0:0xD8].hex()} roots same as used: {[a == b for a, b in zip(v.rootlist(c), v.roots)].count(False)} differ")
    for i, r in enumerate(v.roots): n = v.node(r, i in (7, 8, 12)); print(f"  root {i:2} {ROOTS[i]:11} {[hex(x) for x in r[0]]} type {r[1]} digest {len(r[2])} level {n.level} rows {len(n.rows)}")
    print("containers:", len(v.map), "row", {len(x[2]) for x in v.map.values()}, "id->start/size, not in order:", [(k, x[0]) for k, x in sorted(v.map.items())][:8], "flags", sorted({hex(u32(x[2], 0x14)) for x in v.map.values()}), "ranges", {u32(x[2], 0x4C) for x in v.map.values()})
    for k, x in sorted(v.map.items()):
        if u32(x[2], 0x14) & 10: print("  packed", k, hx(x[2][0x10:], 224))
    print("objects:", {hex(k): v.node(v.objref(x)).level for k, x in v.objects.items()}, "value", {len(x) for x in v.objects.values()})
    todo, seen = [(0x600, "")], 0
    while todo:
        o, p = todo.pop(0); rs = list(v.rows(o)); kinds = {}
        for r in rs: kinds[u16(r.key, 0)] = kinds.get(u16(r.key, 0), 0) + 1
        print(f"folder {p or '/'} object {o:#x} level {v.node(v.objref(v.objects[o])).level} rows by type {({hex(k): n for k, n in kinds.items()})}")
        for r in rs:
            t = u16(r.key, 0); q = p + "/" + name(r.key) if t == 0x30 else None; want = [w for w in names if (q or p or "/").endswith(w)]
            if t == 0x30 and len(r.value) < 100 and u32(r.value, 0x40) & 0x10000000 and u64(r.value, 8) in v.objects: todo.append((u64(r.value, 8), q))
            if t != 0x30 and not (want and p.endswith(want[0]) or not p and "/" in names): continue
            if t == 0x30 and not want: continue
            print(f"  {q or hx(r.key)} type {t:#x}/{u16(r.key,2)} value {len(r.value)} flags {r.flags:#x}")
            if len(r.value) < 0xA8 + 0x28: print("    ", hx(r.value, 120)); continue
            s = r.value[0x28:]; print(f"    attr {u32(s,0x20):#x} sec {u64(s,0x28):#x} size {u64(s,0x30)} alloc {u64(s,0x38)} tag {u32(s,0x54):#x} links {u32(s,0x70)} number {u64(s,0x58)} change {u64(s,16)} node level {Node(r.value,0).level}")
            for a in v.embedded(r.value):
                print(f"    row {hx(a.key, 64)} | {len(a.value)}: {hx(a.value, 64)}")
                if len(a.value) >= 0xB0 and u32(a.value, 0) == 0x88 and u32(a.value, 12) == 0x200: extents(v, a.value)
def check(v):
    bad = n = 0
    def tree(ref, real=None):
        nonlocal bad, n; pages = []; list(v.walk(ref, real, pages))
        for r, real2, _, _ in pages:
            n += 1; b = b"".join(v.at((l if real2 else v.real(l)) * v.cl, v.cl) for l in r[0])
            if DIGEST[r[1]](b) != r[2]: bad += 1; print("  bad digest", [hex(x) for x in r[0]], r[1], r[2].hex())
    for i, r in enumerate(v.roots): tree(r)
    for x in v.objects.values(): tree(v.objref(x))
    for nm, c in (("superblock", v.sb), ("slot0", v.cks[0]), ("slot1", v.cks[1])):
        o = u32(c, 0x78 if nm == "superblock" else 0x58); l = u32(c, 0x7C if nm == "superblock" else 0x5C); t, d = c[o + 0x22], c[o + 0x20 + c[o + 0x23]:][:u32(c, o + 0x24)]; print(nm, "self type", t, DIGEST[t](c[:o] + bytes(l) + c[o + l:]) == d)
    print(f"{n} pages, {bad} bad")
if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="backslashreplace")
    try:
        v = opened(sys.argv[2])
        if isinstance(v, V1): print("boot", v.boot[:0x48].hex(" ", 4)); [print("checkpoint", i, hex(v.slots[i]), "clock", u64(c, 0x40), "roots", [hex(u64(c, u32(c, 0x5C + 4 * k))) for k in range(u32(c, 0x58))]) for i, c in enumerate(v.cks)]; print("objects", [hex(k) for k in v.objects])
        else: {"show": lambda: show(v, sys.argv[3:]), "check": lambda: check(v)}[sys.argv[1]]()
        print("lost:", v.lost, "pages without a signature:", [[hex(x) for x in r[0][0]] for r in v.bad_pages])
    except (Lost, struct.error, IndexError, KeyError, ValueError) as e: print("stopped:", type(e).__name__, e)
