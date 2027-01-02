"""NTFS from raw bytes, for the checks only: what is on the volume, with no judgement. Read-only.

  rawntfs.py IMAGE            a summary: version, label, log state, records with their names and attributes
"""
import re, struct, sys

NAMES = ["$MFT", "$MFTMirr", "$LogFile", "$Volume", "$AttrDef", ".", "$Bitmap", "$Boot", "$BadClus", "$Secure", "$UpCase", "$Extend"]
U = struct.unpack_from


class Attr:
    def __init__(self, r, o):
        self.type, self.length, self.nonresident, n, no, self.flags, self.instance = U("<IIBBHHH", r, o)
        self.raw = a = bytes(r[o:o + self.length]); self.runs, self.unit, self.vcn = [], 0, 0
        self.name = a[no:no + 2 * n].decode("utf-16-le", "surrogatepass")
        if self.nonresident:
            self.vcn, self.last, ro, self.unit = U("<QQHH", a, 16)
            self.alloc, self.size, self.valid = U("<QQQ", a, 40) if not self.vcn else (0, 0, 0)
            self.runs = list(runs(a[ro:]))
        else:
            z, vo = U("<IH", a, 16)
            self.data, self.size = a[vo:vo + z], z


def runs(b):
    i = lcn = 0
    while i < len(b) and b[i]:
        l, o = b[i] & 15, b[i] >> 4
        n = int.from_bytes(b[i + 1:i + 1 + l], "little")
        if o:
            lcn += int.from_bytes(b[i + 1 + l:i + 1 + l + o], "little", signed=True)
        yield n, lcn if o and lcn != -1 else None     # LCN -1 is a hole too (NTFS 1.2)
        i += 1 + l + o


class Record:
    def __init__(self, vol, n, b):
        self.n, self.magic, self.attrs, self.bad = n, b[:4], [], False
        self.fix_at, self.fix_n = U("<HH", b, 4)
        self.seq, self.links, self.first, self.flags, self.used = U("<HHHHI", b, 16)
        self.base = U("<Q", b, 32)[0] & 0xFFFFFFFFFFFF
        self.fixed = vol.unfix(b) if self.magic == b"FILE" else False
        self.in_use, self.folder = bool(self.flags & 1), bool(self.flags & 2)
        self.b = bytes(b)          # the record with its fixups undone
        o = self.first
        while self.magic == b"FILE" and o + 8 <= len(b):
            t, l = U("<II", b, o)
            if t == 0xFFFFFFFF or l < 16 or o + l > len(b): break
            try: self.attrs.append(Attr(b, o))
            except (struct.error, UnicodeError, IndexError, ValueError): self.bad = True
            o += l


class Volume:
    def __init__(self, path, offset=0, size=None):
        self.f, self.offset = open(path, "rb"), offset
        self.f.seek(0, 2); self.length = size or self.f.tell() - offset
        self.boot = b = self.at(0, 512)
        assert b[3:11] == b"NTFS    ", "no NTFS boot sector"
        self.sector, s = U("<HB", b, 11)
        self.cluster = self.sector * (s if s <= 128 else 1 << 256 - s)
        self.sectors, self.mft, self.mirror = U("<QQQ", b, 40)
        c = struct.unpack_from("<b", b, 64)[0]; self.record = c * self.cluster if c > 0 else 1 << -c
        c = struct.unpack_from("<b", b, 68)[0]; self.index = c * self.cluster if c > 0 else 1 << -c
        self.recs = {}
        zero = Record(self, 0, bytearray(self.at(self.mft * self.cluster, self.record)))
        d = [a for a in zero.attrs if a.type == 0x80 and not a.name]
        self.recs[0] = zero
        if not (zero.fixed and d):       # record 0 unusable: its copy in the mirror gives the table's runs
            copy = Record(self, 0, bytearray(self.at(self.mirror * self.cluster, self.record)))
            if copy.fixed: zero = copy; d = [a for a in zero.attrs if a.type == 0x80 and not a.name]
        self.mft_runs = d[0].runs; self.mft_size = d[0].size
        table = [a for a in zero.attrs if a.type == 0x20]
        if table:       # $MFT's own list: each extent record is reached through the runs known so far
            t = table[0].data if not table[0].nonresident else self.read(table[0].runs, table[0].size)
            for typ, _, vcn, ref, _ in self.list_entries(t):
                if typ == 0x80 and vcn:
                    ext = next((a for a in self.load(ref).attrs if a.type == 0x80 and a.vcn == vcn), None)
                    if ext is None:      # not reachable through the runs so far: read again once nothing is missing
                        del self.recs[ref]; break
                    self.mft_runs = self.mft_runs + ext.runs
        for n in range(1, min(self.mft_size, self.length) // self.record): self.load(n)
        self.build()

    def at(self, o, n):
        if o < 0 or o >= self.length or n <= 0: return b""
        self.f.seek(self.offset + o); return self.f.read(min(n, self.length - o))

    def unfix(self, b):
        o, n = U("<HH", b, 4); ok = True
        for i in range(1, n):
            e = i * 512 - 2
            if e + 2 > len(b): return False
            ok &= b[e:e + 2] == b[o:o + 2]; b[e:e + 2] = b[o + 2 * i:o + 2 * i + 2]
        return ok

    def read(self, rl, size):
        out = bytearray()
        for n, lcn in rl:
            if len(out) >= size: break
            if n * self.cluster > self.length and lcn is None: n = self.length // self.cluster
            out += bytes(n * self.cluster) if lcn is None else self.at(lcn * self.cluster, min(n * self.cluster, size - len(out) + self.cluster))
        return bytes(out[:size])

    def load(self, n):
        if n not in self.recs:
            o, left = n * self.record, b""
            for c, lcn in self.mft_runs:      # a record may go on in the next run
                if o < c * self.cluster:
                    left += self.at(lcn * self.cluster + o, min(self.record - len(left), c * self.cluster - o)); o = 0
                    if len(left) >= self.record: break
                else: o -= c * self.cluster
            self.recs[n] = Record(self, n, bytearray(left.ljust(self.record, b"\0")))
        return self.recs[n]

    @staticmethod
    def list_entries(t):
        o = 0
        while o + 26 <= len(t):
            typ, l, nl, no, vcn, ref, inst = U("<IHBBQQH", t, o)
            if l < 26: break
            yield typ, t[o + no:o + no + 2 * nl].decode("utf-16-le", "surrogatepass"), vcn, ref & 0xFFFFFFFFFFFF, inst
            o += l

    def build(self):
        """files: record number -> all its attributes, those of its extension records included; paths: record -> list of paths"""
        self.files = {n: list(r.attrs) for n, r in self.recs.items() if r.magic == b"FILE" and r.in_use and not r.base}
        for n, r in self.recs.items():
            if r.magic == b"FILE" and r.in_use and r.base in self.files and r.base: self.files[r.base] += r.attrs
        self.links = {}
        for n, at in self.files.items():
            for a in at:
                if a.type == 0x30 and not a.nonresident and len(a.data) >= 66:
                    d = a.data; self.links.setdefault(n, []).append((U("<Q", d)[0] & 0xFFFFFFFFFFFF, d[65], d[66:66 + 2 * d[64]].decode("utf-16-le", "surrogatepass")))
        self.paths = {n: sorted({self.path(p, x) for p, ns, x in l if ns != 2}) for n, l in self.links.items()}
        self.by_path = {p: n for n, l in self.paths.items() for p in l}
        v = {a.type: a for a in self.files.get(3, [])}
        info = v[0x70].data if 0x70 in v and not v[0x70].nonresident else b""
        self.version = "%d.%d" % tuple(info[8:10]) if len(info) >= 10 else "?"
        self.flags = U("<H", info, 10)[0] if len(info) >= 12 else None
        self.label = v[0x60].data.decode("utf-16-le", "replace") if 0x60 in v and not v[0x60].nonresident else ""

    def path(self, parent, x):
        parts, seen = [x], set()
        while parent != 5:                      # a chain of folders may be thousands deep (NTFS-VAL-NAME-020)
            l = [y for y in self.links.get(parent, []) if y[1] != 2]
            if not l or parent in seen:
                parts.append("?%d" % parent)
                break
            seen.add(parent)
            parts.append(l[0][2])
            parent = l[0][0]
        return "/".join(reversed(parts))

    def attrs(self, n, typ, name=None):
        return sorted((a for a in self.files[n] if a.type == typ and (name is None or a.name == name)), key=lambda a: a.vcn if a.nonresident else 0)

    def content(self, a):
        """The bytes of an uncompressed attribute given as its list of parts."""
        if not a[0].nonresident: return a[0].data
        d = self.read([r for p in a for r in p.runs], a[0].size)
        return d[:a[0].valid] + bytes(a[0].size - min(a[0].valid, a[0].size))

    def log(self):
        """The two restart pages: (log version, flags, list of clients); flag 2 or no client in use = clean."""
        a = self.attrs(2, 0x80, ""); out = []
        d = self.read([r for p in a for r in p.runs], min(a[0].size, 65536)); page = U("<I", d, 16)[0] or 4096
        for o in (0, page):
            b = bytearray(d[o:o + page])
            if b[:4] != b"RSTR": out.append(b[:4].hex()); continue
            fixed = self.unfix(b); minor, major = U("<hh", b, 26); area = U("<H", b, 24)[0]
            lsn, clients, free, used, fl = U("<QHHHH", b, area)
            out.append({"version": "%d.%d" % (major, minor), "lsn": lsn, "clients": clients, "in_use": used, "flags": fl, "fixups": fixed})
        return out

    def clean(self):
        """Was the volume closed in order? Windows 2000 and older close the log: no client in use. Windows XP and later leave it
        open and set a flag. The current server sets the flag too when a volume is locked, flushed and dismounted (server/tool, `close`), and
        turns the log back to version 1.1; images of tools/lab, dismounted another way, had version 1.1 with two equal pages and no flag."""
        p = [x for x in self.log() if isinstance(x, dict)]
        if not p: return None
        last = max(p, key=lambda x: x["lsn"])
        if bool(last["flags"] & 2) or last["in_use"] == 0xFFFF: return True
        return self.version == "3.1" and len(p) == 2 and p[0]["lsn"] == p[1]["lsn"] and last["version"] == "1.1"


if __name__ == "__main__":
    v = Volume(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 0)
    print("version", v.version, "label", v.label, "volume flags %#x" % v.flags, "cluster", v.cluster, "record", v.record, "index block", v.index, "records", v.mft_size // v.record)
    print("log", v.log(), "clean" if v.clean() else "NOT clean")
    for n in sorted(v.files):
        r = v.recs[n]
        print(n, "/".join(["DIR"] * r.folder) or "-", "fix@%x" % r.fix_at, ascii(v.paths.get(n))[:90], " ".join("%x%s%s" % (a.type, ":" + ascii(a.name)[1:-1] if a.name else "", "*%d" % len(a.runs) if a.nonresident else "") for a in v.files[n])[:140])
