#!/usr/bin/env python3
"""Small ISO 9660 reader for checks: descriptors, directory records, SUSP entries, and the byte place of a structure a field edit names.

Import it, or: python3 isoparse.py IMAGE   prints one line per record (path, block, length, flags, entries).
It reads what is recorded and repairs nothing. Not a source for expected answers. Python 3.8+, stdlib only.
"""
import re
import struct
import sys


class Rec:
    pass


def le32(b, o):
    return struct.unpack_from("<I", b, o)[0]


class Iso:
    def __init__(self, path):
        self.b = bytearray(open(path, "rb").read())
        self.vds = []
        n = 16
        while self.b[n * 2048 + 1:n * 2048 + 6] == b"CD001":
            self.vds.append(n)
            if self.b[n * 2048] == 255:
                break
            n += 1
        self.pvd = next(n for n in self.vds if self.b[n * 2048] == 1) * 2048
        self.bs = struct.unpack_from("<H", self.b, self.pvd + 128)[0]
        self.skip = 0
        self.recs = self.walk(self.pvd)

    def vd(self, typ, version=1):
        for n in self.vds:
            if self.b[n * 2048] == typ and self.b[n * 2048 + 6] == version:
                return n * 2048
        return None

    def rec(self, o):
        b, r = self.b, Rec()
        r.o, r.len, r.xar = o, b[o], b[o + 1]
        r.ext, r.size, r.flags, r.fi = le32(b, o + 2), le32(b, o + 10), b[o + 25], b[o + 32]
        r.id = bytes(b[o + 33:o + 33 + r.fi])
        r.date = bytes(b[o + 18:o + 25])
        r.su = o + 33 + r.fi + (1 - r.fi % 2)
        r.end = o + r.len
        return r

    def dir(self, ext, size):
        out, o, end = [], ext * self.bs, ext * self.bs + size
        while o < end:
            if self.b[o] == 0:
                o = (o // 2048 + 1) * 2048
                continue
            out.append(self.rec(o))
            o += self.b[o]
        return out

    def susp(self, r, skip):
        """Entries of a record in order: (signature, offset in the image, length, area number)."""
        out, o, end, area, hops = [], r.su + skip, r.end, 0, 0
        while True:
            ce = None
            while end - o >= 4:
                ln = self.b[o + 2]
                if ln < 4 or o + ln > end:
                    break
                sig = bytes(self.b[o:o + 2]).decode("latin1")
                out.append((sig, o, ln, area))
                if sig == "CE":
                    ce = (le32(self.b, o + 4), le32(self.b, o + 12), le32(self.b, o + 20))
                if sig == "ST":
                    break
                o += ln
            if ce is None or hops > 200:
                return out
            hops += 1
            area += 1
            o = ce[0] * self.bs + ce[1]
            end = o + ce[2]

    def walk(self, vd):
        root = self.rec(vd + 156)
        dot = self.dir(root.ext + root.xar, root.size)[0]
        self.skip = 0
        for off in (0, 14):
            if self.b[dot.su + off:dot.su + off + 2] == b"SP" and self.b[dot.su + off + 4:dot.su + off + 6] == b"\xbe\xef":
                self.skip = self.b[dot.su + off + 6]
        res, todo = [], [("", "", root.ext + root.xar, root.size)]
        while todo:
            pp, rp, ext, size = todo.pop(0)
            for i, r in enumerate(self.dir(ext, size)):
                skip = 0 if (r.id == b"\0" and pp == "") and self.skip == 0 else self.skip
                r.sue = self.susp(r, skip)
                nm = b"".join(bytes(self.b[o + 5:o + n]) for s, o, n, a in r.sue if s == "NM")
                name = {b"\0": b".", b"\1": b".."}.get(r.id) if i < 2 else None
                r.plain = pp + "/" + (name or r.id).decode("latin1")
                r.rr = rp + "/" + (name or nm or r.id).decode("latin1")
                r.nm = nm
                res.append(r)
                if r.flags & 2 and name is None:
                    todo.append((r.plain, r.rr, r.ext + r.xar, r.size))
        return res

    def find(self, path):
        p = "/" + path.lstrip("/")
        p = "/." if p == "/" else p
        cand = [r for r in self.recs if r.rr == p or r.plain == p]
        if not cand:
            q = p.upper()
            cand = [r for r in self.recs if re.sub(r"\.?;1$", "", r.plain) in (p, q) or re.sub(r";1$", "", r.plain) in (p, q)]
        if not cand and p.count("/") > 1:       # a moved directory's placeholder path: match the end of the path
            tail = p.rsplit("/", 1)[1]
            cand = [r for r in self.recs if r.rr.endswith("/" + tail) and any(s[0] == "CL" for s in r.sue)] or \
                   [r for r in self.recs if r.rr.endswith("/" + tail)]
        if not cand:
            raise KeyError(path)
        return cand[0]

    def ent(self, r, sig, n=1):
        return [e for e in r.sue if e[0] == sig][n - 1]

    def data(self, r):
        o = (r.ext + r.xar) * self.bs
        return bytes(self.b[o:o + r.size])

    def target(self, r):
        """Symbolic link target by RRIP 4.1.3, as bytes."""
        out, cont = [], False
        for s, o, n, a in r.sue:
            if s != "SL":
                continue
            p = o + 5
            while p < o + n:
                f, ln = self.b[p], self.b[p + 1]
                t = b"." if f & 2 else b".." if f & 4 else (b"" if out else b"/") if f & 8 else bytes(self.b[p + 2:p + 2 + ln])
                if cont:
                    out[-1] += t
                else:
                    out.append(t)
                cont = bool(f & 1)
                p += 2 + ln
        if out and out[0] == b"/":
            return b"/" + b"/".join(out[1:])
        return b"/".join(out)

    # ---- the place a field edit names -----------------------------------------------------------------------------------

    def place(self, s):
        """Byte offset in the image of a structure as the records' field edits spell it."""
        b = self.b
        path = None
        m = re.search(r"of path (/?.*?)(?: in (?:the )?(?:tree )?(?:plain|rock-ridge|joliet)(?: tree)?)?$", s)
        if m:
            path = m.group(1)
        n = re.search(r"\(?occurrence (\d+)", s)
        n = int(n.group(1)) if n else 1
        if s == "system area":
            return 0
        m = re.match(r"path table record 1 of the path table \((little|big)-endian\)", s) or re.match(r"(?:the )?path table \((little|big)-endian\)", s)
        if m:
            t = le32(b, self.pvd + 140) if m.group(1) == "little" else struct.unpack_from(">I", b, self.pvd + 148)[0]
            return t * self.bs
        if s.startswith("root directory record"):
            return self.pvd + 156
        if s == "primary descriptor":
            return self.pvd
        m = re.match(r"SL component (\d+) of SL occurrence (\d+)", s)
        if m:
            r = self.find(re.search(r"of path (\S+)", s).group(1))
            p = self.ent(r, "SL", int(m.group(2)))[1] + 5
            for _ in range(int(m.group(1)) - 1):
                p += 2 + b[p + 1]
            return p
        r = self.find(re.sub(r"\[the letter a, 255 times\]", "a" * 255, path))
        m = re.match(r"system use entry (\w\w)", s)
        if m:
            return self.ent(r, m.group(1), n)[1]
        if s.startswith("directory record identifier"):
            return r.o + 33
        if s.startswith("recording date"):
            return r.o + 18
        if s.startswith("system use area"):
            return r.su
        if s.startswith("directory record"):
            return r.o
        if s.startswith("extended attribute record"):
            return r.ext * self.bs
        if s.startswith("extent of"):
            return (r.ext + r.xar) * self.bs
        if s.startswith("continuation area"):
            c = self.ent(r, "CE", 1)[1]
            return le32(b, c + 4) * self.bs
        raise KeyError(s)


def value(v, size):
    """Bytes of an edit value: both16/both32/le16/le32/be16/be32 N, `ASCII text: 217 'A' followed by .BIN`, hex, or text."""
    v = v.strip()
    m = re.match(r"(both|le|be)(16|32)[ :]\s*(\w+)$", v)
    if m:
        k, w, n = m.group(1), m.group(2), int(m.group(3), 0)
        c = "H" if w == "16" else "I"
        return (struct.pack("<" + c, n) if k in ("both", "le") else b"") + (struct.pack(">" + c, n) if k in ("both", "be") else b"")
    m = re.match(r"ASCII text: (\d+) '(.)' followed by (\S+)$", v)
    if m:
        return (m.group(2) * int(m.group(1)) + m.group(3)).encode()
    h = re.sub(r"^hex |\s", "", v)
    if re.fullmatch(r"[0-9a-fA-F]+", h) and len(h) == 2 * size:
        return bytes.fromhex(h)
    if len(v) == size:
        return v.encode("latin1")
    raise ValueError(f"value of {len(v)} characters for {size} bytes: {v[:40]}")


def apply(src, dst, edits):
    """Apply a record's edits in order; every place is found on the unedited image."""
    iso = Iso(src)
    out = bytearray(iso.b)
    for e in edits:
        v = value(e["value"], e["size"])
        if len(v) != e["size"]:
            raise ValueError(f"{len(v)} bytes for size {e['size']} in {e['field']}")
        o = iso.place(e["structure"]) + e["offset"]
        out[o:o + len(v)] = v
    open(dst, "wb").write(out)


if __name__ == "__main__":
    for r in Iso(sys.argv[1]).recs:
        print(r.plain, r.rr if r.nm else "-", r.ext, r.size, f"{r.flags:02x}", " ".join(f"{s}{n}@{a}" for s, o, n, a in r.sue))
