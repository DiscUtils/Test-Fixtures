"""What changed between two raw copies of one volume, by what the bytes belong to; and small edits for trials.

  rawdiff.py BEFORE AFTER                one line per changed record or attribute
  rawdiff.py edit VOLUME OUT KIND        KIND: version-X.Y, no-upgrade-flag, index-block, record, boot
"""
import os, struct, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "host"))
import rawntfs


def place(v, runs, o):
    for c, l in runs:
        if o < c * v.cluster: return l * v.cluster + o
        o -= c * v.cluster


def edit(src, out, kind):
    b = bytearray(open(src, "rb").read()); v = rawntfs.Volume(src); rec = lambda n: place(v, v.mft_runs, n * v.record)
    if kind.startswith("version-") or kind == "no-upgrade-flag":
        for at in (rec(3), v.mirror * v.cluster + 3 * v.record):
            o = at + v.recs[3].first
            while struct.unpack_from("<I", b, o)[0] != 0x70: o += struct.unpack_from("<I", b, o + 4)[0]
            d = o + struct.unpack_from("<H", b, o + 20)[0] + 8
            if kind == "no-upgrade-flag": b[d + 2] &= ~4
            else: b[d:d + 2] = bytes(map(int, kind[8:].split(".")))
        print(kind, "in record 3 and its mirror")
    elif kind == "index-block":
        n = v.by_path["large"]; at = place(v, v.attrs(n, 0xA0, "$I30")[0].runs, 0); b[at + 510:at + 512] = b"\xde\xad"; print("fixup broken in the first index block of /large, byte", at + 510)
    elif kind == "record":
        n = v.by_path["renamed.txt"]; b[rec(n):rec(n) + 4] = b"XXXX"; print("signature gone from record", n, "(/renamed.txt)")
    elif kind == "boot": b[3:11] = bytes(8); print("OEM name of the boot sector zeroed")
    open(out, "xb").write(b)


def main(before, after):
    a, b = open(before, "rb").read(), open(after, "rb").read(); v = rawntfs.Volume(before); w = rawntfs.Volume(after)
    owner = {}
    for x in (v, w):
        for n, at in x.files.items():
            for t in at:
                if t.nonresident:
                    for c, l in t.runs:
                        if l is not None and not (n == 8 and t.name == "$Bad"):
                            for k in range(c): owner[l + k] = (n, "%x:%s" % (t.type, t.name))
    if len(a) != len(b): print("sizes differ", len(a), len(b))
    hit = {}; c = v.cluster
    for k in range(min(len(a), len(b)) // c):
        if a[k * c:k * c + c] != b[k * c:k * c + c]: hit.setdefault(owner.get(k, ("-", "no owner")), []).append(k)
    name = lambda n: ascii((w.paths.get(n) or v.paths.get(n) or ["record %s" % n])[0]) if n != "-" else "free space or boot sector"
    for (n, t), l in sorted(hit.items(), key=str): print("changed clusters %4d  %s %s" % (len(l), name(n), t))
    for n in sorted(set(v.recs) | set(w.recs)):
        x, y = v.recs.get(n), w.recs.get(n)
        if x is None or y is None: print("record", n, "only", "after" if x is None else "before"); continue
        if x.magic != y.magic or x.in_use != y.in_use: print("record %d %s: %s %s -> %s %s" % (n, name(n), x.magic, x.in_use, y.magic, y.in_use)); continue
        p = [(t.type, t.name, t.raw) for t in x.attrs]; q = [(t.type, t.name, t.raw) for t in y.attrs]
        if p != q: print("record %d %s: attributes changed: %s" % (n, name(n), " ".join("%x%s" % (t[0], ":" + t[1] if t[1] else "") for t in q if t not in p) or "one is gone"))
    if not hit: print("no byte changed")


if __name__ == "__main__": edit(*sys.argv[2:5]) if sys.argv[1] == "edit" else main(*sys.argv[1:3])
