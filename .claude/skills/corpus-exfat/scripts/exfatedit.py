#!/usr/bin/env python3
"""The field editor of an unmounted exFAT image, in the words of the catalog's records (rules.md section 5).

    exfatedit.py IMG [STRUCTURE FIELD@OFFSET VALUE]... [--sums TARGET]...

STRUCTURE  where the bytes lie, found on the image as it is before the first edit of the command:
    main|backup boot sector; main|backup boot checksum sector; main|backup extended boot sector N; main|backup OEM parameter N;
    main boot sector excess space; sector N of the volume; FAT entry of cluster N [in FAT K]; cluster N;
    allocation bitmap; allocation bitmap byte N; allocation bitmap byte of cluster N; up-case table; root directory;
    bitmap|up-case|label|GUID entry of the root; directory entry N of the directory of path P; directory of path P;
    File entry of path P; Stream Extension entry of path P; File Name entry N of path P
    Text in brackets and the words `allocation`, `volume` before an entry's name may be there or not, as in the records.
FIELD@OFFSET   a name for the reader of the log, and the byte within the structure. A directory's bytes follow its clusters.
VALUE      in this order, any number: u8|u16le|u32le|u64le NUMBER; u"TEXT" (UTF-16LE); hex bytes; `HH x COUNT` for a fill;
           `copy N bytes of STRUCTURE` (last in the value): the bytes that lie there before the first edit
TARGET     what is computed after the edits, from the bytes then on the disk: main, backup (the boot checksum sector); up-case (TableChecksum);
           GUID, `set of path P`, `set at entry N of path P` (SetChecksum)
Prints one line per edit: the disk offset, old and new bytes. Python 3.10+, standard library only."""
import os
import re
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from exfatread import Vol, sum16, sum32  # noqa: E402


class Wrong(Exception):
    pass


def value(text, editor=None):
    """The bytes of a VALUE."""
    out, s = b"", text.strip()
    while s:
        if editor and (m := re.fullmatch(r"copy (\d+) bytes of (.+)", s)):
            left = int(m[1])
            for o, n in editor.runs(m[2]):
                out += editor.v.at(o, min(n, left))
                left -= min(n, left)
        elif m := re.match(r"u(8|16le|32le|64le)\s+(0x[0-9A-Fa-f]+|\d+)(?=\s|$)", s):
            out += struct.pack({"8": "<B", "16le": "<H", "32le": "<I", "64le": "<Q"}[m[1]], int(m[2], 0))
        elif m := re.match(r'u"([^"]*)"', s):
            out += m[1].encode("utf-16-le", "surrogatepass")
        elif m := re.match(r"([0-9A-Fa-f]{2})\s+x\s+(\d+)(?=\s|$)", s):
            out += bytes([int(m[1], 16)]) * int(m[2])
        elif m := re.match(r"((?:[0-9A-Fa-f]{2})+)(?=\s|$)", s):
            out += bytes.fromhex(m[1])
        else:
            raise Wrong(f"no value: {s[:60]}")
        s = s[m.end():].lstrip()
    return out


def plain(structure):
    s = re.sub(r"\s*\([^)]*\)", "", structure).strip()
    s = re.sub(r"^(volume )?(label|GUID) entry", r"\2 entry", s)
    s = re.sub(r" of the volume$", "", s) if s.startswith("root directory") else s
    s = re.sub(r"^(?:cluster heap alignment|volume excess space) (sector \d+)", r"\1", s)
    s = re.sub(r"^(main|backup)( boot sector excess space| boot checksum sector) of the \w+ boot region$", r"\1\2", s)
    s = re.sub(r"^generic entry (\d+) of the root directory$", r"directory entry \1 of the directory of path /", s)
    s = re.sub(r"^allocation bitmap byte of the bit of cluster", "allocation bitmap byte of cluster", s)
    return re.sub(r"^allocation bitmap of the root$", "allocation bitmap", re.sub(r"^allocation (bitmap entry)", r"\1", s))


class Editor:
    def __init__(self, path):
        self.v, self.path = Vol(path), path

    def folder(self, p):
        if p not in self.v.folders:
            raise Wrong(f"no directory {p}")
        return self.v.folders[p]

    def set_of(self, p):
        s = next((x for x in self.v.sets() if x.path == p), None)
        if s is None:
            raise Wrong(f"no entry set of path {p}")
        return s

    def runs(self, structure):
        """[(disk offset, length)] of the structure's bytes."""
        v, s = self.v, plain(structure)
        if m := re.fullmatch(r"(main|backup) (.*)", s):
            base, ss, what = (0 if m[1] == "main" else 12 * v.ss), v.ss, m[2]
            if what == "boot sector":
                return [(base, 512)]
            if what == "boot checksum sector":
                return [(base + 11 * ss, ss)]
            if what == "boot sector excess space":
                return [(base + 512, ss - 512)]
            if k := re.fullmatch(r"extended boot sector (\d)", what):
                return [(base + int(k[1]) * ss, ss)]
            if k := re.fullmatch(r"OEM parameter (\d)", what):
                return [(base + 9 * ss + 48 * int(k[1]), 48)]
        if m := re.fullmatch(r"sector (\d+)(?: of the volume)?", s):
            return [(int(m[1]) * v.ss, 1 << 30)]
        if m := re.fullmatch(r"FAT entry of cluster (\d+)(?: in FAT (\d))?", s):
            return [(v.fat_place(int(m[1]), int(m[2] or 0)), 4)]
        if m := re.fullmatch(r"cluster (\d+)", s):
            return [(v.place(int(m[1])), v.cluster)]
        bits = [(v.place(a), n * v.cluster) for a, n in v.bit_runs]
        if s == "allocation bitmap":
            return bits
        if m := re.fullmatch(r"allocation bitmap byte (?:(\d+)|of cluster (\d+))", s):
            return self.part(bits, int(m[1]) if m[1] else (int(m[2]) - 2) // 8)
        if s == "up-case table":
            return [(v.place(a), n * v.cluster) for a, n in v.table_runs]
        if s == "root directory":
            s = "directory of path /"
        if m := re.fullmatch(r"(bitmap|up-case|label|GUID) entry of the root", s):
            found = {"bitmap": v.bitmaps, "up-case": v.upcases, "label": v.labels, "GUID": v.guids}[m[1]]
            if not found:
                raise Wrong(f"the root has no {m[1]} entry")
            return [(v.root.offs[found[0][0]], 32)]
        if m := re.fullmatch(r"directory entry (\d+) of the directory of path (/.*)", s):
            return [(self.folder(m[2]).offs[int(m[1])], 32)]
        if m := re.fullmatch(r"directory of path (/.*)", s):
            return [(v.place(a), n * v.cluster) for a, n in self.folder(m[1]).runs]
        if m := re.fullmatch(r"(File|Stream Extension|File Name) entry(?: (\d+))? of path (/.*)", s):
            x, k = self.set_of(m[3]), {"File": 0, "Stream Extension": 1, "File Name": 1 + int(m[2] or 1)}[m[1]]
            if k >= len(x.offs):
                raise Wrong(f"the set of {m[3]} has no entry {k}")
            return [(x.offs[k], 32)]
        raise Wrong(f"no structure: {structure}")

    @staticmethod
    def part(runs, skip):
        out = []
        for o, n in runs:
            if skip < n:
                out.append((o + skip, n - skip))
            skip = max(0, skip - n)
        return out

    def target(self, word):
        """A function that computes the target's checksum after the edits: its places are found now."""
        v = self.v
        if word in ("main", "backup"):
            return lambda f: self.boot(f, word)
        if word == "up-case":
            o = v.root.offs[v.upcases[0][0]]
            return lambda f: self.table(f, o)
        if word == "GUID":
            f0, k = v.root, v.guids[0][0]
        elif m := re.fullmatch(r"set of path (/.*)", word):
            s = self.set_of(m[1])
            f0, k = s.folder, s.at
        elif m := re.fullmatch(r"set at entry (\d+) of path (/.*)", word):
            f0, k = self.folder(m[2]), int(m[1])
        else:
            raise Wrong(f"no target: {word}")
        offs = list(f0.offs)

        def run(f):
            f.seek(offs[k] + 1)
            n = f.read(1)[0]
            raw = b""
            for j in range(k, k + 1 + n):
                f.seek(offs[j] if j < len(offs) else offs[-1] + 32 * (j - len(offs) + 1))
                raw += f.read(32)
            return offs[k] + 2, struct.pack("<H", sum16(raw))
        return run

    def boot(self, f, which):
        ss = self.v.ss
        base = 0 if which == "main" else 12 * ss
        f.seek(base)
        return base + 11 * ss, struct.pack("<I", sum32(f.read(11 * ss), 0, (106, 107, 112))) * (ss // 4)

    def table(self, f, entry):
        f.seek(entry)
        first, size = struct.unpack_from("<IQ", f.read(32), 20)
        raw, c, left = b"", first, size
        while left > 0:
            f.seek(self.v.place(c))
            raw += f.read(min(left, self.v.cluster))
            left -= self.v.cluster
            f.seek(self.v.fat_place(c))
            c, = struct.unpack("<I", f.read(4))
        return entry + 4, struct.pack("<I", sum32(raw))


def write(f, o, new, what):
    f.seek(o)
    old = f.read(len(new))
    f.seek(o)
    f.write(new)
    show = lambda b: b.hex() if len(b) <= 16 else b[:16].hex() + f"... ({len(b)} bytes)"  # noqa: E731
    print(f"{o}: {show(old)} -> {show(new)}  {what}")


def main():
    a = sys.argv[1:]
    if len(a) < 3 or a[0].startswith("-"):
        print(__doc__, file=sys.stderr)
        return 2
    img, sums = a.pop(0), []
    while "--sums" in a:
        i = a.index("--sums")
        sums.append(a[i + 1])
        del a[i:i + 2]
    if len(a) % 3:
        print("exfatedit: edits are STRUCTURE FIELD@OFFSET VALUE", file=sys.stderr)
        return 2
    try:
        e = Editor(img)
        todo = []
        for s, field, val in zip(a[::3], a[1::3], a[2::3]):
            new, runs = value(val, e), e.part(e.runs(s), int(field.rsplit("@", 1)[1]))
            for o, n in runs:
                if new:
                    todo.append((o, new[:n], f"{s}: {field}"))
                new = new[n:]
            if new:
                raise Wrong(f"{s}: {field}: the value does not fit")
        after = [(w, e.target(w)) for w in sums]
        with open(img, "r+b", buffering=0) as f:
            for o, new, what in todo:
                write(f, o, new, what)
            for w, fn in after:
                o, new = fn(f)
                write(f, o, new, f"checksum: {w}")
            os.fsync(f.fileno())
    except (Wrong, IndexError, ValueError) as x:
        print(f"exfatedit: {x}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
