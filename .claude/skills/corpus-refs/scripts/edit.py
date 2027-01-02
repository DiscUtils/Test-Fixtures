#!/usr/bin/env python3
"""Breaks a sound ReFS 3.14 volume in one named way: the host step `$EDIT $IMG WHAT [ARGUMENT...]` of a design. Places come from the structures, not from offsets.

  boot-lost | boot-name NAME | boot-version MAJOR.MINOR | boot-sum          sector 0 zero; the name or version in both boot sectors, the sum right; the sum alone
  superblock-lost | checkpoint-lost | containers-lost | objects-lost        the first superblock; the slot with the higher clock; the first container or object table
  checkpoint-torn                                                           the slot with the higher clock: its first 512 bytes stand, the rest is zero
  folder-count FOLDER N                                                     the number of rows that the folder's root page says it has, every page above made right
  folder-page-lost FOLDER N | runs-page-lost FILE N                         leaf N (from 0) of a folder's tree or of a file's run table
  page-digest FOLDER N                                                      the digest in the reference to leaf N, every page above made right
  data-digest FILE K                                                        digest K of the file's first run, every page above made right
  name PATH NEW                                                             the last name of PATH, as long as before, every page above made right
  log-torn NAME | log-unfinished                                            the second half of the last record with NAME; the record that ends the last transaction of several records. All records behind it are zero
  container-format N | packed-lost FILE K                                   the format number of the first packed container; the first whole sector that starts in the unit of cluster K of FILE, and with it what it holds of the units behind
  packed-apart                                                              the packed bytes of the first packed container in two ranges, with those of the next one between them: no cluster is taken or freed
  cut BYTES                                                                 the image ends there

"every page above made right": the new digest goes into the reference to the page, and so on up to both checkpoints. Prints what it wrote.
"""
import os, struct, sys
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rawlog
from rawrefs import *

WRONG = b"\xEF\xBE\xAD\xDE"


class Edit:
    def __init__(s, path):
        s.path, s.v = path, Volume(path); s.cl, s.new, s.pages = s.v.cl, {}, {}; v = s.v
        def tree(ref, real):
            l = []; list(v.walk(ref, real, l))
            for r, re, n, _ in l: s.pages[tuple(r[0])] = [[x if re else v.real(x) for x in r[0]], bytearray(n.buf), r]
        for i, r in enumerate(v.roots): tree(r, i in (7, 8, 12))
        for x in v.objects.values(): tree(v.objref(x), False)
    def put(s, off, b): s.new[off] = bytes(b)
    def zero(s, off, n): s.put(off, bytes(n))
    def changed(s, key):
        """page `key` was changed in place: its digest goes into every reference to it, and so on up to both checkpoints"""
        real, buf, r = s.pages[key]; old, new = r[2], DIGEST[r[1]](bytes(buf)); pat = b"".join(struct.pack("<Q", x) for x in key); hits = 0
        for i, c in enumerate(real): s.put(c * s.cl, buf[i * s.cl:(i + 1) * s.cl])
        s.pages[key][2] = (r[0], r[1], new)
        for k, (_, b, _) in list(s.pages.items()):
            p, did = b.find(pat), False
            while p >= 0:
                q = b.find(old, p, p + 0x80)
                if q >= 0 and k != key: b[q:q + len(old)] = new; did = True
                p = b.find(pat, p + 8)
            if did: hits += 1; s.changed(k)
        for i, c in enumerate(s.v.cks):
            at = s.v.slots[i] * s.cl; b = bytearray(s.new.get(at, c)); p = b.find(pat); q = b.find(old, p, p + 0x80) if p >= 0 else -1
            if q >= 0:
                hits += 1; b[q:q + len(old)] = new; o, l = u32(b, 0x58), u32(b, 0x5C); d = o + 0x20 + b[o + 0x23]; n = u32(b, o + 0x24)
                b[d:d + n] = DIGEST[b[o + 0x22]](bytes(b[:o]) + bytes(l) + bytes(b[o + l:])); s.put(at, b)
        if not hits: raise SystemExit("no reference to the page at %s" % (key,))
    def table(s, path):
        """number of a folder's table"""
        o = 0x600
        for part in [x for x in path.split("/") if x]: o = u64(s.row(o, part).value, 8)
        return o
    def row(s, o, nm):
        for r in s.v.rows(o):
            if u16(r.key, 0) == 0x30 and name(r.key) == nm: return r
        raise SystemExit("no name " + nm)
    def leaves(s, path):
        l = []; list(s.v.walk(s.v.objref(s.v.objects[s.table(path)]), False, l)); return [x for x in l if not x[2].level]
    def runs(s, path):
        """(the row of the file, the value of its run table)"""
        d, _, n = path.rpartition("/"); r = s.row(s.table(d), n); return r, next(a.value for a in s.v.embedded(r.value) if len(a.value) >= 0xB0 and u32(a.value, 0) == 0x88)
    def key_place(s, buf, key, inside=None):
        n = Node(bytes(buf), 0x50)
        for e in n.index:
            r = n.h + (e & 0xFFFF); k = r + u16(buf, r + 4)
            if buf[k:k + u16(buf, r + 6)] == key: return k if inside is None else buf.index(inside, r + u16(buf, r + 10))
        raise SystemExit("the row is not on its page")
    def holder(s, path):
        d, _, n = path.rpartition("/"); key = b"\x30\x00\x01\x00" + n.encode("utf-16-le")
        return next(tuple(x[0][0]) for x in s.leaves(d) if any(bytes(r.key) == key for r in x[2].rows)), key
    def longer(s, b, value, ranges):
        """a container row gets one range more: the rows behind it move up into the free part of the page"""
        n = Node(bytes(b), 0x50); h, end, free = n.h, u32(b, n.h + 4), u32(b, n.h + 8); q = b.index(value); r = max(x for x in (h + (e & 0xFFFF) for e in n.index) if x < q); size = u32(b, r)
        if free < 16: raise SystemExit("the page has no room")
        b[r + size + 16:h + end + 16] = b[r + size:h + end]; z = q + len(value) - 16; b[z:z + 32] = ranges; struct.pack_into("<I", b, r, size + 16); struct.pack_into("<I", b, r + 12, len(value) + 16); struct.pack_into("<I", b, q + 0x4C, 2)
        struct.pack_into("<II", b, h + 4, end + 16, free - 16); ks = h + u32(b, h + 16)
        for i, e in enumerate(n.index):
            if h + (e & 0xFFFF) > r: struct.pack_into("<I", b, ks + 4 * i, e + 16)
    brief = False
    def save(s):
        with open(s.path, "r+b") as f:
            for o, b in sorted(s.new.items()): f.seek(o); f.write(b); s.brief or print(f"{len(b)} bytes at {o:#x}")
            f.flush(); os.fsync(f.fileno())


def records(path): return sorted((x for x in rawlog.scan(path) if x["type"] == 2), key=lambda x: x["lsn"])


def vsum(b):
    s = 0
    for i, x in enumerate(b[:u16(b, 0x14)]):
        if i >= 3 and i not in (0x16, 0x17): s = ((s >> 1 | s << 15) & 0xFFFF) + x & 0xFFFF
    return s


def main(path, what, *a):
    if what == "cut":
        os.truncate(path, int(a[0], 0)); print("the image ends at", int(a[0], 0)); return
    e = Edit(path); v = e.v; page = lambda ref, real: [e.zero((x if real else v.real(x)) * v.cl, v.cl) for x in ref[0]]
    if what.startswith("boot-"):
        b = bytearray(v.boot); places = [0, v.size - v.sec]
        if what == "boot-lost": return e.zero(0, v.sec) or e.save()
        if what == "boot-sum": b[0x16:0x18] = b"\xEF\xBE"; places = [0]
        elif what == "boot-name": b[3:11] = a[0].encode().ljust(8, b"\0")
        elif what == "boot-version": b[0x28:0x2A] = bytes(int(x) for x in a[0].split("."))
        else: raise SystemExit(__doc__)
        if what != "boot-sum": struct.pack_into("<H", b, 0x16, vsum(b))
        for p in places: e.put(p, b)
    elif what == "superblock-lost": e.zero(0x1E * v.cl, v.cl)
    elif what == "checkpoint-lost": e.zero(v.slots[v.best] * v.cl, v.cl)
    elif what == "checkpoint-torn": e.zero(v.slots[v.best] * v.cl + 512, v.cl - 512)
    elif what == "folder-count":
        ref = v.objref(v.objects[e.table(a[0])]); k = tuple(ref[0]); b = e.pages[k][1]; old = u64(b, 0x50 + 0x20); struct.pack_into("<Q", b, 0x50 + 0x20, int(a[1])); print("rows said before:", old); e.changed(k)
    elif what == "containers-lost": page(v.roots[7], True)
    elif what == "objects-lost": page(v.roots[0], False)
    elif what == "folder-page-lost": page(e.leaves(a[0])[int(a[1])][0], False)
    elif what == "runs-page-lost": page(v.ref(Node(e.runs(a[0])[1], 0).rows[int(a[1])].value, 0), False)
    elif what == "page-digest":
        r, _, _, up = e.leaves(a[0])[int(a[1])]; k = tuple(up[-1][0]); b = e.pages[k][1]; q = b.index(r[2]); b[q:q + len(r[2])] = WRONG * 2 if len(r[2]) == 8 else bytes(len(r[2])); e.changed(k)
    elif what == "data-digest":
        row, val = e.runs(a[0]); x = Node(val, 0).rows[0].value; w = len(x[24:]) // u32(x, 20); w = w if w in (4, 32) else 8; d = x[24 + int(a[1]) * w:24 + int(a[1]) * w + w]
        k, key = e.holder(a[0]); b = e.pages[k][1]; q = e.key_place(b, key, d); b[q:q + 4] = WRONG; e.changed(k)
    elif what == "name":
        k, key = e.holder(a[0]); b = e.pages[k][1]; q = e.key_place(b, key); n = a[1].encode("utf-16-le")
        if len(n) != len(key) - 4: raise SystemExit("the new name has another length")
        b[q + 4:q + len(key)] = n; e.changed(k)
    elif what == "log-torn":
        l = records(path); i = max(i for i, x in enumerate(l) if a[0].encode("utf-16-le") in v.at(x["at"], 4096 * max(1, x["blocks4k"])) and any(v.at(x["at"] + 2048, 2048)))
        if not any(x["tx"] for x in l[i:i + 1]): raise SystemExit("the record with the name holds no step")
        e.zero(l[i]["at"] + 2048, 2048); [e.zero(x["at"], 4096 * max(1, x["blocks4k"])) for x in l[i + 1:]]; print("torn:", hex(l[i]["lsn"]), "behind it:", len(l) - i - 1)
    elif what == "log-unfinished":
        l = records(path); i = max(i for i, x in enumerate(l) if any(b and not b[0][1] & 1 and b[-1][1] & 2 for b in x["tx"]))
        [e.zero(x["at"], 4096 * max(1, x["blocks4k"])) for x in l[i:]]; print("gone:", hex(l[i]["lsn"]), "and behind it:", len(l) - i - 1)
    elif what == "packed-lost":
        row, val = e.runs(a[0]); x = Node(val, 0).rows[0].value; u = v.unit(u64(x, 0) + int(a[1]))
        if not u or u[1] >= u[2]: raise SystemExit("that cluster does not lie in a packed unit")
        q = -(-u[0] // 512) * 512; e.zero(q, 512); print("sector", hex(q), "of the unit at", hex(u[0]), "of", u[2], "bytes, stored in", u[1])
        if q >= u[0] + u[1]: raise SystemExit("no sector starts in that unit")
    elif what == "packed-apart":
        at = lambda c: (u64(c[2], len(c[2]) - 16), u64(c[2], len(c[2]) - 8)); packed = sorted(c for c in v.map if u32(v.map[c][2], 0x14) & 8)
        one, two = next((a, b) for a, b in zip(packed, packed[1:]) if sum(at(v.map[a])) == at(v.map[b])[0]); (a, n), (b, m) = at(v.map[one]), at(v.map[two]); half = n // 2
        old = b"".join(v.at(v.real(a + i) * v.cl, v.cl) for i in range(n + m)); new = old[:half * v.cl] + old[n * v.cl:] + old[half * v.cl:n * v.cl]
        for i in range(half, n + m): e.put(v.real(a + i) * v.cl, new[i * v.cl:(i + 1) * v.cl])
        for key in list(e.pages):
            if v.map[one][2] in (b_ := e.pages[key][1]):
                e.longer(b_, v.map[one][2], struct.pack("<4Q", a, half, a + half + m, n - half)); q = b_.index(v.map[two][2]); struct.pack_into("<Q", b_, q + len(v.map[two][2]) - 16, a + half); e.changed(key)
        e.brief = True; print(f"container {one:#x}: {half} clusters at {a:#x} and {n - half} at {a + half + m:#x}; container {two:#x}: {m} at {a + half:#x}")
    elif what == "container-format":      # of the first packed container only: the files in the others stay readable
        first = min(k for k, c in v.map.items() if u32(c[2], 0x14) & 10)
        for k, (_, b, _) in list(e.pages.items()):
            did = False
            for c in [v.map[first]]:
                if (q := b.find(c[2])) >= 0: struct.pack_into("<I", b, q + 0x30, int(a[0])); did = True
            if did: e.changed(k)
    else: raise SystemExit(__doc__)
    e.save()


if __name__ == "__main__": main(*sys.argv[1:])
