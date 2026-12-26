#!/usr/bin/env python3
"""The field editor of a SquashFS image: names a structure by where it is in the tree, and writes its fields. A host step:
`$SQFSEDIT $IMG COMMAND ...`. SquashFS has no checksum, so nothing else changes.

Usage: sqfsedit.py IMAGE [--at BYTE] COMMAND ...      --at: where the superblock is, when not at 0
  show PLACE                       the fields, their image bytes and values
  set PLACE FIELD=VALUE...         write fields; FIELD is a name, or +OFFSET:SIZE from the structure's first byte
  bytes PLACE HEX[*N]              write bytes at the structure's first byte
  pad HEX                          fill everything behind bytes_used with the pattern (a marker, not zeros: what a reader past the end gets)
  insert POSITION HEX              put these bytes before this byte of the volume; no reference is changed
  gap POSITION BYTES               move this byte of the volume and all behind it up by BYTES, a hole of the host file before it, and raise every
                                   position that leads there: superblock, files, fragments, index words. The metadata must be stored uncompressed
  grow BYTES [HEX]                 make the file this long, the new part filled with the pattern (without one: zeros)
  cut BYTES                        cut the file there

PLACE  sb | opts | inode:PATH | inode#N (stored number) | dirhdr:PATH:N | dirent:PATH (that name's entry) | dirent:PATH:N (entry N of a folder) |
       diridx:PATH:N | frag:N | id:N | export:N (inode number N's) | xhdr | xid:N | xattr:PATH:N | xval:PATH:N | xool:PATH:N (the value's own
       record, for one out of line) | word:TABLE:N | meta:TABLE:N (block N's 2-byte header) | block:PATH:N (data block N) | raw:BYTE
TABLE  inode, dir (meta only), frag, id, export, xattr (the id table), kv (meta only: names and values)
VALUE  a number; =NUMBER sets, and +N, -N, |N, ^N change what is there; hex:...; or what another structure is: pos:PLACE (its image byte),
       ref:PLACE (metadata block << 16 | offset, as references spell it), blk:PLACE and off:PLACE (its two parts), old:PLACE.FIELD
Every place and value is found on the image as it was; then all is written. A structure in a compressed metadata block is refused: build the base with
-noI -noX -noF -noId. Exit 1 when a place is not there.
"""
import os
import re
import sys
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parent / "buildcheck"), str(Path(__file__).resolve().parents[4] / "tools" / "corpus" / "common")]
import memlimit  # noqa: E402,F401
import sqfs  # noqa: E402


class Usage(Exception):
    pass


def number(t):
    try:
        return int(t, 0)
    except ValueError:
        raise Usage(f"{t!r} is no number") from None


def pattern(text, n=None):
    raw, _, times = text.partition("*")
    b = bytes.fromhex(raw) * number(times or "1")
    if n is None:
        return b
    return (b * (n // len(b) + 1))[:n] if b else bytes(n)


class Editor:
    def __init__(self, path, at=0):
        self.path, self.at, self.img, self.writes = path, at, sqfs.Image(path, at), []

    # ---- places
    def table(self, name):
        t = {"frag": self.img.fragments, "id": self.img.ids, "export": self.img.export, "xattr": self.img.xattrs}.get(name)
        if t is None:
            raise Usage(f"no table {name!r} here")
        return t

    def stream(self, name):
        s = {"inode": self.img.inode_table, "dir": self.img.dir_table, "kv": self.img.xattr_table}.get(name)
        return s if s is not None else self.table(name).stream

    def listing(self, path):
        return self.img.dir(self.img.lookup(path))

    @staticmethod
    def nth(items, n, what):
        if not 0 <= n < len(items):
            raise Usage(f"{what}: {n} of {len(items)}")
        return items[n]

    def place(self, text):
        kind, _, rest = text.partition(":")
        img = self.img
        if text == "sb":
            return img.sb
        if text == "opts":
            if img.comp_opts is None:
                raise Usage("no compressor options block")
            return img.comp_opts
        if text == "xhdr":
            return self.table("xattr").header
        if text.startswith("inode#"):
            n = number(text[6:])
            got = [i for i in img.inodes if i.inode_number == n]
            if len(got) != 1:
                raise Usage(f"{len(got)} inodes have the number {n}")
            return got[0]
        if kind == "inode":
            return img.lookup(rest)
        if kind == "raw":
            return img.at(number(rest))
        if kind == "frag":
            return self.nth(self.table("frag").entries, number(rest), text)
        if kind == "id":
            return self.nth(self.table("id").entries, number(rest), text)
        if kind == "export":
            return self.nth(self.table("export").entries, number(rest) - 1, text)
        if kind == "xid":
            return self.nth(self.table("xattr").entries, number(rest), text)
        path, _, n = rest.rpartition(":")
        if kind == "dirent":
            if path and re.fullmatch(r"\d+", n):
                return self.nth(self.listing(path).entries, number(n), text)
            return img.entry(rest)
        if not path or not re.fullmatch(r"\d+", n):
            raise Usage(f"no such place: {text}")
        n = number(n)
        if kind == "dirhdr":
            return self.nth(self.listing(path).headers, n, text)
        if kind == "diridx":
            return self.nth(img.lookup(path).index, n, text)
        if kind in ("xattr", "xval", "xool"):
            e = self.nth(img.xattr_list(img.lookup(path)), n, text)
            if kind == "xool" and not e.ool:
                raise Usage(f"{text}: that value is inline")
            return e if kind == "xattr" else e.val if kind == "xval" else e.ool_val
        if kind == "word":
            self.nth(self.table(path).words, n, text)
            return img.word(self.table(path), n)
        if kind == "meta":
            return img.at(self.nth(self.stream(path).blocks, n, text).pos)._get("H", "header")
        if kind == "block":
            return self.nth(img.blocks(img.lookup(path)), n, text)
        raise Usage(f"no such place: {text}")

    # ---- values
    def reference(self, text):
        r = self.place(text)
        if r.stream is None:
            raise Usage(f"{text} is not in a metadata block: it has no reference")
        return r.stream.ref(r.soff)

    def value(self, text, old):
        if text[:1] in "+-|^" and text[1:]:
            n = number(text[1:])
            return {"+": old + n, "-": old - n, "|": old | n, "^": old ^ n}[text[0]]
        kind, _, rest = text.partition(":")
        if kind == "pos":
            return self.place(rest).pos
        if kind in ("ref", "blk", "off"):
            b, o = self.reference(rest)
            return {"ref": b << 16 | o, "blk": b, "off": o}[kind]
        if kind == "old":
            where, _, field = rest.rpartition(".")
            v = getattr(self.place(where), field, None)
            if not isinstance(v, int):
                raise Usage(f"{rest}: no such number")
            return v
        return number(text)

    def field(self, r, name, what):
        m = re.fullmatch(r"\+(\w+):(\d+)", name)
        if m:
            return number(m[1]), int(m[2])
        if name not in r.layout:
            raise Usage(f"{what} has no field {name!r}: {', '.join(k for k in r.layout if '[' not in k)}")
        return r.layout[name]

    def put(self, r, rel, data, what):
        """Note a write byte by byte range: a field over the end of a metadata block goes on behind the next header."""
        at = 0
        while at < len(data):
            pos, n = r.byte_pos(rel + at), 1
            while at + n < len(data) and r.byte_pos(rel + at + n) == pos + n:
                n += 1
            self.writes.append((pos, data[at:at + n], what))
            at += n

    def set(self, place, edits):
        r = self.place(place)
        for e in edits:
            name, eq, v = e.partition("=")
            if not eq:
                raise Usage(f"FIELD=VALUE: {e}")
            off, size = self.field(r, name, place)
            old = r.raw(off, size)
            if v.startswith("hex:"):
                new = bytes.fromhex(v[4:])
                if len(new) != size:
                    raise Usage(f"{place} {name}: {size} bytes, not {len(new)}")
            else:
                n = self.value(v, int.from_bytes(old, "little"))
                if not -(1 << size * 8 - 1) <= n < 1 << size * 8:
                    raise Usage(f"{place} {name}: {n} does not fit {size} bytes")
                new = (n % (1 << size * 8)).to_bytes(size, "little")
            if new == old:
                raise Usage(f"{place} {name} holds {old.hex()} already: the edit would change nothing")
            self.put(r, off, new, f"{place} {name}: {old.hex()} -> {new.hex()}")

    def commit(self):
        spans = sorted((p, p + len(d)) for p, d, _ in self.writes)
        if any(b[0] < a[1] for a, b in zip(spans, spans[1:])):
            raise Usage("two of the edits write the same byte")
        with open(self.path, "r+b") as f:
            for pos, data, what in self.writes:
                if pos + len(data) > self.img.size:
                    raise Usage(f"{what}: behind the end of the image")
                f.seek(self.at + pos)
                f.write(data)
                print(f"@{self.at + pos}+{len(data)} {what}")

    def gap(self, at, n):
        """Every absolute position from `at` on is raised by n, then the bytes themselves move. References inside the metadata tables count
        from their table's start and stay. A file's or fragment's blocks move whole or not at all."""
        img, sb = self.img, self.img.sb
        if img.errors:
            raise Usage(f"not a sound image: {img.errors[0]}")
        if not img.data_start <= at < sb.bytes_used or n <= 0:
            raise Usage(f"{at}+{n}: the gap must lie behind the data's start ({img.data_start}) and before the end ({sb.bytes_used})")
        starts = ["inode_table_start", "directory_table_start"] + [f for f in ("fragment_table_start", "lookup_table_start", "id_table_start", "xattr_id_table_start")
                                                                  if getattr(sb, f) != sqfs.NONE64]
        if at > sb.inode_table_start:
            raise Usage("the gap must lie before the inode table, or at its start")
        self.set("sb", [f"{f}=+{n}" for f in ["bytes_used", *starts]])
        for i in img.inodes:
            blocks = [b for b in img.blocks(i) if not b.hole] if i.inode_type in (2, 9) else []
            if blocks:
                first, end = blocks[0].pos, max(b.pos + b.stored for b in blocks)
                if first < at < end:
                    raise Usage(f"byte {at} is inside the blocks of inode {i.inode_number} ({first} to {end})")
                if first >= at:
                    self.set(f"inode#{i.inode_number}", [f"start_block=+{n}"])
        for k, f in enumerate(img.fragments.entries if img.fragments else []):
            if f.start_block < at < f.start_block + (f.size & 0xFFFFFF):
                raise Usage(f"byte {at} is inside fragment block {k}")
            if f.start_block >= at:
                self.set(f"frag:{k}", [f"start_block=+{n}"])
        for name, t in (("frag", img.fragments), ("id", img.ids), ("export", img.export), ("xattr", img.xattrs)):
            for k in range(len(t.words) if t else 0):
                self.set(f"word:{name}:{k}", [f"word=+{n}"])
        if img.xattrs:
            self.set("xhdr", [f"xattr_table_start=+{n}"])
        self.commit()
        with open(self.path, "r+b") as f:
            f.seek(self.at + at)
            rest = f.read()
            f.truncate(self.at + at)
            f.seek(self.at + at + n)
            f.write(rest)
        print(f"@{self.at + at}+{n} gap: {len(rest)} bytes moved to {self.at + at + n}")

    def show(self, place):
        r = self.place(place)
        for k, (off, size) in r.layout.items():
            v = getattr(r, k)
            try:
                at = r.byte_pos(off)
            except sqfs.SqfsError:
                at = "compressed"
            print(f"{k}\t@{at}\t+{off}:{size}\t{v.hex() if isinstance(v, bytes) else f'{v} (0x{v:x})' if v >= 0 else v}")
        if r.stream is not None:
            print("reference\t" + "%d:%d" % r.stream.ref(r.soff))


def main(argv):
    if len(argv) < 2:
        raise Usage("IMAGE COMMAND ...")
    path, argv, at = argv[0], argv[1:], 0
    if argv[0] == "--at":
        at, argv = number(argv[1]), argv[2:]
    cmd, a = argv[0], argv[1:]
    if cmd == "grow" and len(a) in (1, 2):
        size, now = number(a[0]), os.path.getsize(path)
        if size <= now:
            raise Usage(f"the image has {now} bytes already")
        with open(path, "ab") as f:
            f.write(pattern(a[1], size - now)) if len(a) == 2 else f.truncate(size)
        return 0
    if cmd == "insert" and len(a) == 2:
        pos, new = at + number(a[0]), pattern(a[1])
        with open(path, "r+b") as f:
            f.seek(pos)
            rest = f.read()
            if not rest:
                raise Usage("the image ends before that")
            f.seek(pos)
            f.write(new + rest)
        return 0
    if cmd == "cut" and len(a) == 1:
        if number(a[0]) >= os.path.getsize(path):
            raise Usage("the image is no longer than that")
        os.truncate(path, number(a[0]))
        return 0
    ed = Editor(path, at)
    if cmd == "show" and len(a) == 1:
        ed.show(a[0])
    elif cmd == "set" and len(a) >= 2:
        ed.set(a[0], a[1:])
        ed.commit()
    elif cmd == "bytes" and len(a) == 2:
        r, data = ed.place(a[0]), pattern(a[1])
        ed.put(r, 0, data, f"{a[0]} bytes")
        ed.commit()
    elif cmd == "gap" and len(a) == 2:
        ed.gap(number(a[0]), number(a[1]))
    elif cmd == "pad" and len(a) == 1:
        n = ed.img.size - ed.img.sb.bytes_used
        if n <= 0:
            raise Usage("nothing lies behind bytes_used")
        ed.put(ed.img.at(ed.img.sb.bytes_used), 0, pattern(a[0], n), "pad")
        ed.commit()
    else:
        raise Usage(f"no such command: {' '.join(argv)[:120]}")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except (Usage, sqfs.SqfsError) as e:
        print(f"sqfsedit: {e}", file=sys.stderr)
        sys.exit(1)
