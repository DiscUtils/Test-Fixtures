"""One FAT volume on a disk image, its fields as they are stored: what the field editor (fatedit.py), the tally (tally_fat.py) and the
reader (fatread.py) share. Nothing here checks a value: a field that makes no sense gives a layout that makes none, or LookupError.

Offsets are those of linux:include/uapi/linux/msdos_fs.h (fat_boot_sector, fat_boot_fsinfo, msdos_dir_entry, msdos_dir_slot) and the
layout that of linux:fs/fat/inode.c fat_fill_super. Python 3.9+, standard library only."""
import os
import re
import struct

BPB = {   # name: (offset, bytes)
    "sector_size": (11, 2), "sec_per_clus": (13, 1), "reserved": (14, 2), "fats": (16, 1), "root_entries": (17, 2), "sectors16": (19, 2),
    "media": (21, 1), "fat_length16": (22, 2), "secs_track": (24, 2), "heads": (26, 2), "hidden": (28, 4), "sectors32": (32, 4)}
EXT16 = {"drive": (36, 1), "state": (37, 1), "bootsig": (38, 1), "serial": (39, 4)}   # then the label (43, 11) and the type text (54, 8)
EXT32 = {"fat_length32": (36, 4), "flags": (40, 2), "version": (42, 2), "root_cluster": (44, 4), "info_sector": (48, 2), "backup_sector": (50, 2),
         "drive": (64, 1), "state": (65, 1), "bootsig": (66, 1), "serial": (67, 4)}   # then the label (71, 11) and the type text (82, 8)
INFO = {"lead_sig": (0, 4), "struct_sig": (484, 4), "free_count": (488, 4), "next_free": (492, 4), "trail_sig": (508, 4)}
ENTRY = {"name": (0, 11), "attr": (11, 1), "ntres": (12, 1), "ctime_cs": (13, 1), "ctime": (14, 2), "cdate": (16, 2), "adate": (18, 2), "starthi": (20, 2),
         "time": (22, 2), "date": (24, 2), "start": (26, 2), "size": (28, 4)}
MAX_FAT12 = 0xFF4
FLOPPY = {320: (1, 64, 1), 360: (1, 64, 2), 640: (2, 112, 1), 720: (2, 112, 2)}   # sectors: sectors per cluster, root entries, FAT sectors (inode.c floppy_defaults)


def num(b):
    return int.from_bytes(b, "little")


def checksum(name):
    """The checksum of an 11-byte short name (msdos_fs.h fat_checksum)."""
    s = 0
    for c in name:
        s = (((s & 1) << 7) + (s >> 1) + c) & 0xFF
    return s


def slot_units(e):
    """The 26 name bytes of a long-name slot."""
    return e[1:11] + e[14:26] + e[28:32]


def short_text(raw, codepage="cp437"):
    """The 8.3 name of 11 bytes as text."""
    raw = b"\xe5" + raw[1:] if raw[0] == 5 else raw
    base, ext = (x.decode(codepage, "replace").rstrip(" ") for x in (raw[:8], raw[8:11]))
    return base + ("." + ext if ext else "")


class Vol:
    def __init__(self, path, write=False):
        self.f = open(path, "r+b" if write else "rb", buffering=0)          # not buffered: `extents` moves the descriptor too
        self.bytes = os.fstat(self.f.fileno()).st_size
        self.load()

    def close(self):
        self.f.close()

    def rd(self, off, n):
        if off < 0:
            return b""
        out = []
        self.f.seek(off)
        while n > 0:
            d = self.f.read(n)
            if not d:
                break
            out.append(d)
            n -= len(d)
        return b"".join(out)

    def wr(self, off, data):
        self.f.seek(off)
        data = memoryview(data)
        while data:
            data = data[self.f.write(data):]

    def load(self):
        """Read the boot sector and work out the layout: `ok` is False when it cannot be used."""
        b = self.boot = self.rd(0, 512).ljust(512, b"\0")
        self.b = {k: num(b[o:o + n]) for k, (o, n) in BPB.items()}
        self.no_bpb = not any(b[11:28])
        if self.no_bpb and self.bytes // 512 in FLOPPY:
            spc, ents, fatlen = FLOPPY[self.bytes // 512]
            self.b.update(sector_size=512, sec_per_clus=spc, reserved=1, fats=2, root_entries=ents, sectors16=self.bytes // 512, fat_length16=fatlen)
        g = self.b
        self.fat32 = not g["fat_length16"]
        g.update({k: num(b[o:o + n]) for k, (o, n) in (EXT32 if self.fat32 else EXT16).items()})
        self.label_at = 71 if self.fat32 else 43
        self.type_at = 82 if self.fat32 else 54
        self.ss, self.spc = g["sector_size"], g["sec_per_clus"]
        self.fatlen = g["fat_length32"] if self.fat32 else g["fat_length16"]
        self.total = g["sectors16"] or g["sectors32"]
        self.cs = self.ss * self.spc
        self.fat_at = g["reserved"] * self.ss
        self.root_at = self.fat_at + g["fats"] * self.fatlen * self.ss
        self.root_sectors = g["root_entries"] * 32 // self.ss if self.ss else 0
        self.data_at = self.root_at + self.root_sectors * self.ss
        self.ok = bool(self.cs)
        self.clusters = max(0, (self.total * self.ss - self.data_at) // self.cs) if self.ok else 0
        self.bits = 32 if self.fat32 else 16 if self.clusters > MAX_FAT12 else 12
        self.room = self.fatlen * self.ss * 8 // self.bits                   # the entries a FAT copy has room for
        self.max = min(self.clusters, max(self.room - 2, 0)) + 2             # the first cluster number that is none
        self.bad, self.eoc = {12: (0xFF7, 0xFF8), 16: (0xFFF7, 0xFFF8), 32: (0x0FFFFFF7, 0x0FFFFFF8)}[self.bits]

    # ---- the FAT
    def fat_off(self, n, copy=0):
        return self.fat_at + copy * self.fatlen * self.ss + (n * 3 // 2 if self.bits == 12 else n * self.bits // 8)

    def raw(self, n, copy=0):
        """The stored value of entry n, on FAT32 with its high four bits."""
        d = self.rd(self.fat_off(n, copy), 4 if self.bits == 32 else 2)
        if len(d) < 2:
            raise LookupError(f"FAT entry {n} is not on the disk")
        v = num(d)
        return v if self.bits != 12 else v >> 4 if n & 1 else v & 0xFFF

    def fat(self, n, copy=0):
        return self.raw(n, copy) & 0x0FFFFFFF

    def put(self, n, v, copy=0):
        off = self.fat_off(n, copy)
        if self.bits == 12:
            old = num(self.rd(off, 2))
            v = (old & 0xF) | v << 4 if n & 1 else (old & 0xF000) | v
        self.wr(off, struct.pack("<I" if self.bits == 32 else "<H", v))

    def extents(self, off, end):
        """The parts of [off, end) of the disk that are not a hole of the file."""
        fd = self.f.fileno()
        end = min(end, self.bytes)
        while off < end:
            try:
                a = os.lseek(fd, off, os.SEEK_DATA)
                b = os.lseek(fd, a, os.SEEK_HOLE)
            except (OSError, AttributeError):
                if hasattr(os, "SEEK_DATA"):
                    return
                a, b = off, end
            if a >= end:
                return
            yield a, min(b, end)
            off = b

    def table(self, copy=0):
        """{cluster: raw value} of every entry that is not 0, from the parts of the FAT copy that hold data."""
        out, start = {}, self.fat_off(0, copy)
        if self.bits == 12:
            d = self.rd(start, self.fatlen * self.ss)
            for n in range(min(self.max, len(d) * 2 // 3)):
                p = n * 3 // 2
                v = d[p] | (d[p + 1] << 8 if p + 1 < len(d) else 0)
                v = v >> 4 if n & 1 else v & 0xFFF
                if v:
                    out[n] = v
            return out
        w, code = self.bits // 8, "I" if self.bits == 32 else "H"
        for a, b in self.extents(start, start + min(self.fatlen * self.ss, self.max * w)):
            a -= (a - start) % w
            while a < b:
                d = self.rd(a, min(1 << 20, b - a))
                d = d[:len(d) // w * w]
                if not d:
                    break
                if d.strip(b"\0"):
                    n0 = (a - start) // w
                    for i, v in enumerate(struct.unpack(f"<{len(d) // w}{code}", d)):
                        if v:
                            out[n0 + i] = v
                a += len(d)
        return out

    def cluster(self, n):
        return self.data_at + (n - 2) * self.cs

    def chain(self, start, most=1 << 22):
        """(the clusters from `start`, how the chain ends: `end`, `free`, `bad`, `range`, `loop`, `one`)."""
        out, seen, c = [], set(), start
        while True:
            if c < 2 or c >= self.max:
                return out, ("free" if c == 0 else "one" if c == 1 else "range")
            if c in seen or len(out) >= most:
                return out, "loop"
            seen.add(c)
            out.append(c)
            c = self.fat(c)
            if c >= self.eoc:
                return out, "end"
            if c == self.bad:
                return out, "bad"

    # ---- directories
    def root_ref(self):
        """The root folder: None for the FAT12/16 region, else its first cluster."""
        return self.b["root_cluster"] if self.fat32 else None

    def slots(self, clus):
        """[(byte offset, 32 bytes)] of every slot of a folder, also those behind the end marker."""
        parts = [(self.root_at, self.b["root_entries"] * 32)] if clus is None else [(self.cluster(c), self.cs) for c in self.chain(clus)[0]]
        out = []
        for at, n in parts:
            d = self.rd(at, n)
            out += [(at + i, d[i:i + 32]) for i in range(0, len(d) - 31, 32)]
        return out

    def start(self, e):
        return num(e[26:28]) | (num(e[20:22]) << 16 if self.fat32 else 0)

    def live(self, clus):
        """The live entries of a folder up to its end marker, no slot and no label among them: [{"off", "raw", "n": its slot number, "slots":
        the long-name slots right before it, as stored, [(offset, raw)], "long": their name or None}]. A set counts when it is whole, in order and
        carries the entry's checksum."""
        out, pend = [], []
        for n, (off, e) in enumerate(self.slots(clus)):
            if e[0] == 0:
                break
            if e[0] == 0xE5:
                pend = []
            elif e[11] == 0x0F:
                pend.append((off, e))
            elif e[11] & 8:
                pend = []
            else:
                out.append({"off": off, "raw": e, "n": n, "slots": pend, "long": self.long_name(pend, e)})
                pend = []
        return out

    @staticmethod
    def long_name(slots, e):
        first = next((i for i in reversed(range(len(slots))) if slots[i][1][0] & 0x40), None)
        if first is None:
            return None
        slots = slots[first:]
        ids = [s[1][0] & 0x3F for s in slots]
        if ids != list(range(len(slots), 0, -1)) or len(slots) > 20 or any(s[1][13] != checksum(e[:11]) for s in slots):
            return None
        raw = b"".join(slot_units(s[1]) for s in reversed(slots))
        units = struct.unpack(f"<{len(raw) // 2}H", raw)
        return units[:units.index(0)] if 0 in units else units

    def find(self, path):
        """The entry record of a path; a part is matched with the long or the short name, case ignored."""
        clus, hit = self.root_ref(), None
        for part in [p for p in path.split("/") if p]:
            hit = next((x for x in self.live(clus) if part.lower() in (short_text(x["raw"][:11]).lower(), short_text(x["raw"][:11], "latin-1").lower(),
                                                                       units_text(x["long"]).lower())), None)
            if hit is None:
                raise LookupError(f"no entry {part!r} of {path}")
            clus = self.start(hit["raw"]) or self.root_ref()
        return hit

    def folder(self, path):
        hit = self.find(path)
        return self.root_ref() if hit is None else self.start(hit["raw"])

    # ---- the editor's addresses
    def addr(self, a):
        """N; bpb+OFF; bkboot+OFF; fsinfo+OFF; sector:N+OFF; cluster:N+OFF; root+OFF; dir:/PATH:N+OFF (slot N of a folder); entry:/PATH+OFF; slot:/PATH:K+OFF (the
        long-name slot of ordinal K); data:/PATH:N+OFF (the N-th cluster of a chain, from 0). OFF may be a field's name."""
        m = re.fullmatch(r"(.*?)(?:\+(0x[0-9a-fA-F]+|\d+|[a-z_0-9]+))?", a, re.S)
        head, plus = m[1], m[2] or "0"
        if re.fullmatch(r"0x[0-9a-fA-F]+|\d+", head):
            return int(head, 0) + int(plus, 0)
        kind, _, rest = head.partition(":")
        fields = {"bpb": {**BPB, **(EXT32 if self.fat32 else EXT16), "label": (self.label_at, 11), "fstype": (self.type_at, 8)}, "fsinfo": INFO, "entry": ENTRY, "dir": ENTRY}
        fields["bkboot"] = fields["bpb"]
        plus = int(plus, 0) if re.fullmatch(r"0x[0-9a-fA-F]+|\d+", plus) else fields[kind][plus][0]
        if kind == "bpb":
            return plus
        if not self.ok:
            raise LookupError("the boot sector holds no usable layout: give a byte offset")
        if kind in ("fsinfo", "bkboot"):
            return self.b["info_sector" if kind == "fsinfo" else "backup_sector"] * self.ss + plus
        if kind == "root":
            return (self.root_at if not self.fat32 else self.cluster(self.b["root_cluster"])) + plus
        if kind == "sector":
            return int(rest, 0) * self.ss + plus
        if kind == "cluster":
            return self.cluster(int(rest, 0)) + plus
        if kind == "entry":
            return self.find(rest)["off"] + plus
        path, k = rest.rsplit(":", 1)
        k = int(k, 0)
        if kind == "slot":
            return next(off for off, e in self.find(path)["slots"] if e[0] & 0x3F == k) + plus
        if kind == "data":
            return self.cluster(self.chain(self.folder(path))[0][k]) + plus
        if kind == "dir":
            at = self.slots(self.folder(path))
            if k >= len(at):
                raise LookupError(f"folder {path} has no slot {k}")
            return at[k][0] + plus
        raise LookupError(f"unknown address {a!r}")

    def number(self, w):
        """A cluster number or a value: N; clus:/PATH:N (the N-th cluster of a chain, -1 the last); free:N (the N-th free cluster); eoc; bad; max (the first number
        behind the last cluster); root. `W+N` and `W-N` too."""
        m = re.fullmatch(r"(clus:.*:-?\d+)([+-]\d+)?", w, re.S) or re.fullmatch(r"(.*?)([+-]\d+)?", w, re.S)
        w, plus = (m[1], int(m[2] or 0)) if m[1] else (w, 0)
        kind, _, rest = w.partition(":")
        if kind == "clus":
            path, k = rest.rsplit(":", 1)
            return self.chain(self.folder(path))[0][int(k)] + plus
        if kind == "free":
            used, k = self.table(), int(rest)
            for n in range(2, self.max):
                if n not in used:
                    if k == 0:
                        return n + plus
                    k -= 1
            raise LookupError("no free cluster")
        return {"eoc": self.eoc | 7, "bad": self.bad, "max": self.max, "root": self.b.get("root_cluster", 0)}[w] + plus if w in ("eoc", "bad", "max", "root") else int(w, 0) + plus


def units_text(units):
    return struct.pack(f"<{len(units)}H", *units).decode("utf-16-le", "replace") if units is not None else ""


def slot_bytes(ordinal, last, name, short, terminator=True):
    """The 32 bytes of the slot `ordinal` of `name` for the 11-byte short name `short`."""
    u = list(struct.unpack(f"<{len(name.encode('utf-16-le')) // 2}H", name.encode("utf-16-le")))
    if len(u) % 13:
        u += ([0] if terminator else [0xFFFF])
        u += [0xFFFF] * (-len(u) % 13)
    p = struct.pack("<13H", *u[(ordinal - 1) * 13:ordinal * 13])
    return bytes([ordinal | (0x40 if last else 0)]) + p[:10] + b"\x0f\0" + bytes([checksum(short)]) + p[10:22] + b"\0\0" + p[22:]
