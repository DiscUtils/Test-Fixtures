#!/usr/bin/env python3
"""The UDF field editor: change named fields of an unmounted image, and recompute a descriptor's checksum or CRC only when asked to.
Structures are found and fields are laid out as in tools/corpus/common/tally_udf.py. In a design it is the host step
`$UDFEDIT $IMG COMMAND ...`; every change is printed as `<byte offset>: <old hex> -> <new hex>`, which the build log keeps.

Usage: udfedit.py IMG COMMAND ...

  show WHERE                       the descriptor's place, tag state and fields
  set WHERE --tag T EDIT...        change fields. T says what is recomputed after the edits: crc, checksum, both, none (no default)
  make WHERE KIND --tag T EDIT...  a new descriptor of KIND (a layout name: td, usd, vdp, aed, ie, te, sbd, lvid, fe ...) over a zeroed
                                   block, its tag's identifier, version, location and CRC length filled in, its version and serial
                                   number those of the volume's primary volume descriptor
  copy WHERE TO [--tag T] [--count N]   the block at WHERE to block TO; with --tag its location becomes TO's. --count: N blocks, as they are
  zero WHERE [COUNT]               blocks of zeros
  data PATH OFFSET HEX             bytes of a file's data
  ads PATH --tag T [--form F] [--size N] [--split BYTES] [--aed BLOCK] [--per N] [--loop 1] SPEC...   the allocation descriptors anew: SPEC
                                   TYPE:BYTES:BLOCK[:PART], F short, long or extended. --split without SPEC: the extents it has, cut into
                                   pieces of BYTES. --aed: what does not fit the entry goes to new allocation extent descriptors there and in the blocks
                                   behind it, each full one ending with a pointer to the next; --per: N of them in each; --loop: the last
                                   one points back to the first
  chain PATH COUNT BLOCK           PATH's entry becomes strategy 4096 with an indirect entry behind it, which leads through COUNT - 1 more pairs
                                   from BLOCK on to a copy of the entry with strategy 4 (2 x COUNT blocks, the last unused)
  ea PATH --tag T [--impl N] [--app N] [--pad N] [--at N] ATTR...   the extended attribute space anew, the allocation descriptors behind it moved.
                                   ATTR: header (only the header), none (no space at all), raw:HEX, TYPE:HEX (the 12-byte header made for
                                   it), impl:IDENT:SUFFIXHEX:USEHEX, app:IDENT:SUFFIXHEX:USEHEX, implck: and appck: the same with the
                                   header checksum of UDF before the use. --impl, --app: the two locations (else the first attribute
                                   of the region, 0xFFFFFFFF without one). --at: the location in the header's tag (else the entry's block)
  fid-add DIR INDEX NAME ICB [EDIT...]   a file identifier descriptor before the INDEX-th (-1: at the end). NAME 8:TEXT, 16:TEXT, hex:HEX or
                                   empty; ICB a path or BLOCK:PART
  fid-remove DIR INDEX             take one out
  fid-fill DIR PREFIX COUNT ICB LAST  in place of all but the parent: COUNT entries PREFIX-001 and on that name ICB (BLOCK:PART), the last one's
                                   name made LAST characters long with `z`, to end the directory where it must
  fid-set DIR INDEX EDIT...        change one: fields of `fid`, name=NAME, use=HEX, padding=HEX. All fid commands recompute the tags of
                                   the entries they write; a tag.* edit is made after that and stays; tag.checksum=ok: valid again;
                                   tag.crc=ok: the CRC and checksum for the length that the tag names, also past the entry's end;
                                   name_length and impl_length change the number only, not the bytes
  count FILES DIRS                 add to (or, with a -, take from) the integrity descriptor's numbers of files and directories, and those
                                   the virtual allocation table repeats
  to-efe PATH                      a file entry becomes an extended one (of the same tag version), its creation time the modification time
  to-fe PATH                       an extended file entry becomes a file entry; object size, creation time and stream directory go
  vat-set N BLOCK                  entry N of the virtual allocation table; N -1: one more entry at the end
  vat-file NAME BLOCK HEX          a file in the root of a volume with a virtual partition, as the next session writes it: its entry, the
                                   data in it, at BLOCK of the partition below, reached through a new entry of the table
  meta-file NAME HEX               a file in the root of a volume with a metadata partition: its entry, the data in it, in the first free block
  take PART:BLOCK:COUNT / give ... mark blocks used or free in that partition's unallocated space bitmap and in its count in the
                                   integrity descriptor. PART is a type 1 or sparable map; a virtual one has no bitmap, and a metadata
                                   one's is the file meta:bitmap, whose data `data` cannot reach: both are refused
  mark                             text of its own into what belongs to nothing: the rest of each file entry's block and of the last block of
                                   each file's data, and the zeroed free blocks (16 at most) behind each used run of the partition
  other vds BLOCK                  a copy of the main descriptor sequence at BLOCK for a volume of another name, with a root directory of its
                                   own that holds only the file `other`
  other main                       the main sequence itself leads to that other volume, the reserve one still to the right one
  other meta                       the metadata file becomes another copy of the partition, whose root holds only `other`; the mirror stays
  spare-file NAME BLOCK COUNT     a new file in the root, entry at BLOCK and COUNT blocks behind it, each remapped by one of the first
                                  entries of every sparing table (packets of one block); the blocks' own places get a text
  other sparing PATH [N]           the first packet of PATH's data moves to a spare one, its old place gets the mark's text; table N (0, the
                                   first) leads to a third packet with other data, the further tables to the right one
  other fsd|root|file LOCATION SECTOR [PART]   valid data for a reader that computes a wrong place: at SECTOR a file set descriptor, a root
                                   directory with only the file `other`, or only that file, for block LOCATION of partition PART (0). The
                                   root of an `fsd` is two blocks behind it, the file two behind the root, in both numbers

WHERE  sector:N (absolute block), lb:PART:N (logical block), anchor:N, main:NAME[:i] reserve:NAME[:i] both:NAME[:i] (the i-th descriptor
       of the kind in a volume descriptor sequence, i from 0; both edits the two copies), lvid[:i], fsd, sparing:i, path:/p (its file
       entry), next:/p (the block after it), aed:n:/p (the n-th allocation extent descriptor), streams:/p (the stream directory's file
       entry), stream:NAME:/p, sysstreams, sysstream:NAME, vat, meta:file|mirror|bitmap, space:unalloc_bitmap|unalloc_table|freed_bitmap|freed_table,
       vrs:K (2048 bytes, K-th step from byte 32768). Paths are the names as the driver shows them. PATH and DIR may also be
       streams:/p, stream:NAME:/p, sysstreams or sysstream:NAME.
In any argument `[WHERE]` is the block number the descriptor at WHERE has in its partition, `[ad:N:/p]` the block of the N-th extent of
a file and `[ad:N:/p+K]` the K-th block of that extent, as they are before the command.
EDIT   FIELD=VALUE, FIELD a name of the layout; mapN.FIELD (partition map N of an lvd), adN.type|length|block|partition|use, freeN sizeN
       iu.FIELD (lvid), entryN.original|mapped (sparing), @OFFSET=HEX (from the descriptor's start).
VALUE  a number, or +N or ^N: the field's value now plus N (of the field's size) or with the bits N turned; @OFFSET=+HEX and @OFFSET=^HEX the same for bytes (little-endian); HEX for bytes as hex:..; LENGTH:BLOCK[:PART[:USEHEX]] for an address; for a text 8:TEXT, 16:TEXT (its length byte is
       set) or hex:..; parts of a value by a further name: .ident .flags .suffix (identifier), .length (text), .type .tz .year .month
       .day .hour .minute .second .centi .hundreds .micro (time), .length .block .partition .use (address; .length with its type bits)

Exit 0 done, 1 the thing named is not there, 2 a wrong call. Nothing is written unless all of a command's edits are possible.
"""
import re
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[4] / "tools" / "corpus" / "common"))
import tally_udf as tu  # noqa: E402

FORMS = {"short": 0, "long": 1, "extended": 2, "inline": 3}
STEP = {0: 8, 1: 16, 2: 20}


class Missing(Exception):
    pass


class Usage(Exception):
    pass


def number(text):
    return int(text, 0)


def unhex(text):
    try:
        return bytes.fromhex(text)
    except ValueError:
        raise Usage(f"not hex: {text[:40]}")


def name_bytes(text):
    """8:TEXT, 16:TEXT, hex:HEX or empty -> compressed unicode"""
    kind, _, rest = text.partition(":")
    if text == "":
        return b""
    if kind == "hex":
        return unhex(rest)
    if kind == "8":
        return b"\x08" + rest.encode("latin-1") if rest else b""
    if kind == "16":
        return b"\x10" + rest.encode("utf-16-be", "surrogatepass") if rest else b""
    raise Usage(f"a name is 8:TEXT, 16:TEXT or hex:HEX, not {text!r}")


class Editor:
    def __init__(self, path):
        self.path = path
        self.disk = tu.Disk(path)
        self.v = tu.Volume(self.disk)
        self.changes = {}                                      # {offset: bytes}, written at the end

    # -- bytes
    def read(self, off, n):
        out = bytearray(self.disk.read(off, n))
        out += bytes(n - len(out))
        for o, b in self.changes.items():
            a, z = max(o, off), min(o + len(b), off + n)
            if a < z:
                out[a - off:z - off] = b[a - o:z - o]
        return bytes(out)

    def write(self, off, data):
        if off + len(data) > self.disk.size or off < 0:
            raise Missing(f"byte {off} is past the image's end")
        self.changes[off] = bytes(data) if off not in self.changes or len(self.changes[off]) <= len(data) \
            else bytes(data) + self.changes[off][len(data):]

    def commit(self):
        self.disk.close()
        with open(self.path, "r+b") as f:
            for off, new in self.changes.items():
                f.seek(off)
                old = f.read(len(new))
                for m in re.finditer(rb"\x01+(?:\x00{1,7}\x01+)*", bytes(a != b for a, b in zip(old, new))):
                    a, z = m.span()
                    show = lambda b: b.hex() if len(b) <= 48 else b[:24].hex() + f"...({len(b)} bytes)"  # noqa: E731
                    print(f"{off + a}: {show(old[a:z])} -> {show(new[a:z])}")
                f.seek(off)
                f.write(new)

    def bs(self):
        if not self.v.bs:
            raise Missing("no anchor: the block size is not known")
        return self.v.bs

    # -- places
    def entry(self, path):
        """The file entry of a path (names as the driver shows them, hidden ones too)."""
        v = self.v
        if not v.fsd:
            raise Missing("no file set descriptor: " + "; ".join(v.errors))
        _, b, p, _ = tu.get(v.fsd["data"], "fsd", "root")
        e = v.icb(b, p)
        for part in [x for x in path.split("/") if x]:
            for x in v.fids(e):
                shown, _ = tu.file_name(x["name"])
                if not x["chars"] & 12 and shown == part.encode("utf-8", "surrogateescape"):
                    e = v.icb(x["icb"][1], x["icb"][2])
                    break
            else:
                raise Missing(f"{path}: no {part!r}")
        return e

    def stream_dir(self, long_ad, what):
        if not long_ad[0]:
            raise Missing(f"{what} has no stream directory")
        return self.v.icb(long_ad[1], long_ad[2], hidden=True)

    def stream(self, sd, name):
        for x in self.v.fids(sd):
            if tu.cs0(x["name"]) == name:
                return self.v.icb(x["icb"][1], x["icb"][2], hidden=True)
        raise Missing(f"no stream {name!r}")

    def named(self, path):
        """The file entry of a PATH or DIR of a command"""
        kind, _, rest = path.partition(":")
        if kind not in ("streams", "stream", "sysstreams", "sysstream"):
            return self.entry(path)
        if kind.startswith("sys"):
            of, what = tu.get(self.v.fsd["data"], "fsd", "streams"), "the file set"
        else:
            name, what = (None, rest) if kind == "streams" else rest.rsplit(":", 1)
            e = self.entry(what)
            if e["name"] != "efe":
                raise Missing(f"{what} is no extended file entry")
            of, rest = tu.get(e["data"], "efe", "streams"), name
        sd = self.stream_dir(of, what)
        return sd if kind.endswith("streams") else self.stream(sd, rest)

    def number_of(self, m):
        """The block number that `[WHERE]` stands for"""
        kind, _, rest = m[1].partition(":")
        if kind != "ad":
            return str(self.places(m[1])[0][3])
        i, _, path = rest.partition(":")
        path, _, k = path.partition("+")
        x = self.named(path)["extents"]
        if number(i) >= len(x) or number(k or "0") * self.bs() >= x[number(i)][1]:
            raise Missing(f"{m[0]}: {len(x)} extents" + (f", that one of {x[number(i)][1]} bytes" if number(i) < len(x) else ""))
        return str(x[number(i)][2] + number(k or "0"))

    def places(self, where):
        """[(byte offset, bytes, structure name or None, the tag's location)] of a WHERE"""
        bs, v = self.bs(), self.v
        kind, _, rest = where.partition(":")

        def block(n, location=None, name=None):
            d = self.read(n * bs, bs)
            return (n * bs, d, name or tu.NAMES.get(tu.get(d, "td", "tag.ident")), n if location is None else location)

        def entry(e):
            return block(v.physical(e["block"], e["part"]), e["block"])
        if kind in ("sector", "anchor"):
            return [block(number(rest))]
        if kind == "lb":
            p, _, n = rest.partition(":")
            return [block(v.physical(number(n), number(p)), number(n))]
        if kind in ("main", "reserve", "both"):
            name, _, i = rest.partition(":")
            out = []
            for w in ("main", "reserve") if kind == "both" else (kind,):
                hits = [r for r in v.sequences.get(w, {"seq": []})["seq"] if r["name"] == name]
                if number(i or "0") >= len(hits):
                    raise Missing(f"{where}: {len(hits)} of that kind in the {w} sequence")
                out.append(block(hits[number(i or "0")]["block"]))
            return out
        if kind == "lvid":
            hits = getattr(v, "lvids", [])
            i = number(rest) if rest else len(hits) - 1
            if not 0 <= i < len(hits):
                raise Missing(f"{where}: {len(hits)} integrity descriptors")
            return [block(hits[i]["block"])]
        if kind == "fsd":
            if not v.fsd:
                raise Missing("no file set descriptor")
            return [block(v.fsd["physical"], v.fsd["block"])]
        if kind == "sparing":
            m = next((m for m in v.maps if m["kind"] == "sparable"), None)
            if not m or number(rest) >= len(m["locations"]):
                raise Missing(f"{where}: no such sparing table")
            n = m["locations"][number(rest)]
            size = max(bs, (m["table_size"] + bs - 1) // bs * bs)
            return [(n * bs, self.read(n * bs, size), "sparing", n)]
        if kind == "path":
            return [entry(self.entry(rest))]
        if kind == "next":
            e = self.entry(rest)
            return [block(v.physical(e["icb"][0] + 1, e["icb"][1]), e["icb"][0] + 1)]
        if kind == "aed":
            i, _, path = rest.partition(":")
            e = self.entry(path)
            a, self.aed_form = e["aeds"], e["form"]
            if number(i) >= len(a):
                raise Missing(f"{where}: {len(a)} allocation extent descriptors")
            return [block(a[number(i)]["physical"], a[number(i)]["block"], "aed")]
        if kind in ("streams", "stream"):
            return [entry(self.named(where))]
        if kind in ("sysstreams", "sysstream"):
            return [entry(self.named(where))]
        if kind == "vat":
            if not v.vat:
                raise Missing("no virtual allocation table")
            return [entry(v.vat["entry"])]
        if kind == "meta":
            m = next((m for m in v.maps if m["kind"] == "metadata"), None)
            if not m or rest not in ("file", "mirror", "bitmap") or m[rest + "_location"] == tu.NONE32:
                raise Missing(where)
            return [block(v.physical(m[rest + "_location"], m["base"]), m[rest + "_location"])]
        if kind == "space":
            m = tu.base_map(v)
            ln, n = tu.get(m["pd"], "pd", rest)
            if not ln & 0x3FFFFFFF:
                raise Missing(f"{where}: the partition header names none")
            return [block(v.physical(n, v.maps.index(m)), n)]
        if kind == "vrs":
            off = v.session * bs + 32768 + 2048 * number(rest)
            return [(off, self.read(off, 2048), "vrs", None)]
        raise Usage(f"no such place: {where}")

    # -- fields
    def locate(self, d, name, field):
        """(offset, type) of a field in the descriptor d of kind `name`"""
        m = re.fullmatch(r"(map|ad|entry)(\d+)\.(.+)", field)
        if m:
            what, i, sub = m[1], int(m[2]), m[3]
            if what == "map" and name == "lvd":
                at = 440
                for _ in range(i):
                    if not d[at + 1]:
                        raise Missing(f"{field}: no such map")
                    at += d[at + 1]
                return self.sub("map1" if d[at] == 1 else "map2", sub, at)
            if what == "entry" and name == "sparing":
                return 56 + 8 * i + {"original": 0, "mapped": 4}[sub], "u32"
            if what == "ad" and name in ("fe", "efe", "use", "aed"):
                at, form = self.ads_at(d, name)
                step = STEP[form]
                at += step * i
                parts = {"length": (at, "adlen"), "type": (at, "adtype"), "raw": (at, "u32")}
                parts.update({"block": (at + 12, "u32"), "partition": (at + 16, "u16"), "recorded": (at + 4, "u32"), "information": (at + 8, "u32")}
                             if step == 20 else {"block": (at + 4, "u32")})
                if step == 16:
                    parts.update({"partition": (at + 8, "u16"), "use": (at + 10, "b6")})
                if sub not in parts:
                    raise Usage(f"{field}: one of {', '.join(parts)}")
                return parts[sub]
        m = re.fullmatch(r"(free|size)(\d+)", field)
        if m and name == "lvid":
            n = tu.get(d, "lvid", "partitions")
            return 80 + 4 * int(m[2]) + (4 * n if m[1] == "size" else 0), "u32"
        if field.startswith("iu.") and name == "lvid":
            return self.sub("lvidiu", field[3:], 80 + 8 * tu.get(d, "lvid", "partitions"))
        if name not in tu.LAYOUT:
            raise Usage(f"{field}: no fields are known here ({name}); use @OFFSET=HEX")
        return self.sub(name, field, 0)

    def sub(self, struct_name, field, base):
        lay = tu.LAYOUT[struct_name]
        if field in lay:
            return base + lay[field][0], lay[field][1]
        head, _, tail = field.rpartition(".")
        if head in lay:
            off, kind = lay[head]
            parts = {"regid": {"flags": (0, "u8"), "ident": (1, "text23"), "suffix": (24, "b8")},
                     "ts": {"year": (2, "u16"), "type": (0, "tstype"), "tz": (0, "tstz"),
                            **{k: (4 + i, "u8") for i, k in enumerate(("month", "day", "hour", "minute", "second", "centi", "hundreds", "micro"))}},
                     "long": {"length": (0, "u32"), "block": (4, "u32"), "partition": (8, "u16"), "use": (10, "b6")},
                     "short": {"length": (0, "u32"), "block": (4, "u32")}, "ext": {"length": (0, "u32"), "block": (4, "u32")},
                     "lb": {"block": (0, "u32"), "partition": (4, "u16")},
                     "cs": {"type": (0, "u8"), "info": (1, "text63")}}.get(kind, {})
            if kind[0] == "d":
                parts = {"length": (int(kind[1:]) - 1, "u8")}
            if tail in parts:
                return base + off + parts[tail][0], parts[tail][1]
        raise Usage(f"no field {field!r} in {struct_name}: {', '.join(sorted(lay))}")

    def ads_at(self, d, name):
        if name == "aed":
            return 24, self.aed_form
        form = tu.get(d, "fe", "icb.flags") & 7
        if form not in STEP:
            raise Missing("the data is in the ICB: no allocation descriptors")
        return {"fe": 176, "efe": 216, "use": 40}[name] + (tu.get(d, name, "ea_length") if name != "use" else 0), form

    def encode(self, kind, text, old):
        """The bytes of VALUE for a field of `kind`; old: its bytes now"""
        n = len(old)
        if text.startswith("hex:"):
            b = unhex(text[4:])
            if len(b) > n:
                raise Usage(f"{len(b)} bytes for a field of {n}")
            return b + bytes(n - len(b))
        if kind in ("u8", "u16", "u32", "u64"):
            x = int.from_bytes(old, "little")
            x = (x + number(text[1:])) % (1 << 8 * n) if text[:1] == "+" else x ^ number(text[1:]) if text[:1] == "^" else number(text)
            if not 0 <= x < 1 << 8 * n:
                raise Usage(f"{text} does not fit {kind}")
            return x.to_bytes(n, "little")
        if kind in ("adlen", "adtype"):
            w = int.from_bytes(old, "little")
            x = number(text)
            w = w & 0xC0000000 | x & 0x3FFFFFFF if kind == "adlen" else w & 0x3FFFFFFF | x << 30
            return w.to_bytes(4, "little")
        if kind in ("tstype", "tstz"):
            w, x = int.from_bytes(old, "little"), number(text)
            return (w & 0xFFF | x << 12 if kind == "tstype" else w & 0xF000 | x & 0xFFF).to_bytes(2, "little")
        if kind.startswith("text"):
            b = text.encode("latin-1")
            if len(b) > n:
                raise Usage(f"{text!r} is longer than {n}")
            return b + bytes(n - len(b))
        if kind in ("ext", "short", "long", "lb"):
            p = text.split(":")
            if kind == "lb":
                return struct.pack("<IH", number(p[0]), number(p[1]) if len(p) > 1 else 0)
            if kind != "long":
                return struct.pack("<II", number(p[0]), number(p[1]))
            use = unhex(p[3]) if len(p) > 3 else old[10:]
            return struct.pack("<IIH", number(p[0]), number(p[1]), number(p[2]) if len(p) > 2 else 0) + (use + bytes(6))[:6]
        if kind[0] == "d":
            b = name_bytes(text)
            if len(b) > n - 1:
                raise Usage(f"the text takes {len(b)} bytes of {n - 1}")
            return b + bytes(n - 1 - len(b)) + bytes([len(b)])
        raise Usage(f"a {kind} field is set by hex:.. or by its parts")

    def edited(self, d, name, edits):
        d = bytearray(d)
        for e in edits:
            field, eq, value = e.partition("=")
            if not eq:
                raise Usage(f"not FIELD=VALUE: {e}")
            if field.startswith("@"):
                off, new = number(field[1:]), unhex(value.lstrip("^+"))
                old = bytes(d[off:off + len(new)])
                if value.startswith("^"):
                    new = bytes(x ^ y for x, y in zip(new, old))
                elif value.startswith("+"):
                    new = ((int.from_bytes(new, "little") + int.from_bytes(old, "little")) % (1 << 8 * len(new))).to_bytes(len(new), "little")
            else:
                off, kind = self.locate(d, name, field)
                n = {"adlen": 4, "adtype": 4, "tstype": 2, "tstz": 2}.get(kind) or (int(kind[4:]) if kind.startswith("text") else tu.size_of(kind))
                new = self.encode(kind, value, bytes(d[off:off + n]))
            if off + len(new) > len(d):
                raise Usage(f"{field}: past the descriptor's block")
            d[off:off + len(new)] = new
        return d

    @staticmethod
    def retag(d, what):
        if what in ("crc", "both"):
            n = tu.get(d, "td", "tag.crc_length")
            if 16 + n > len(d):
                raise Usage(f"CRC length {n} runs past the descriptor's block: --tag checksum or none")
            struct.pack_into("<H", d, 8, tu.crc16(d[16:16 + n]))
        if what in ("checksum", "both"):
            d[4] = tu.tag_checksum(d)
        return d

    # -- commands
    def do_show(self, where):
        for off, d, name, loc in self.places(where):
            bad = [] if name == "vrs" else tu.tag_problems(d, loc)
            print(f"{where}: byte {off}, block {off // self.v.bs}, {name or 'no descriptor'}, tag {'+'.join(bad) + ' wrong' if bad else 'valid'}")
            for f, (o, kind) in tu.LAYOUT.get(name, {}).items():
                x = tu.get(d, name, f)
                if isinstance(x, bytes):
                    x = {"r": lambda b: "%d %r %s" % (b[0], tu.regid(b)[1], b[24:].hex()), "d": lambda b: "%r length %d" % tu.dstring(b)}.get(
                        kind[0], lambda b: b.hex() if any(b) else "zeros")(x)
                print(f"  {f:22} @{o:<4} {x}")
            if name == "lvd":
                print("  maps @440", d[440:440 + min(tu.get(d, name, "map_table_length"), 256)].hex())

    def do_set(self, where, tag, edits):
        for off, d, name, _ in self.places(where):
            new = self.edited(d, name, edits)
            if name == "vrs":
                if tag != "none":
                    raise Usage("a recognition descriptor has no tag: --tag none")
            else:
                self.retag(new, tag)
            self.write(off, new)

    def do_make(self, where, name, tag, edits):
        if name not in tu.TAGGED:
            raise Usage(f"KIND: one of {', '.join(sorted(tu.TAGGED))}")
        if "pvd" not in self.v.records:
            raise Missing("no primary volume descriptor: the version and the serial number of its tags are not known")
        version, serial = (tu.get(self.v.records["pvd"]["data"], "td", k) for k in ("tag.version", "tag.serial"))
        for off, d, _, loc in self.places(where):
            new = bytearray(len(d))
            crc = {"td": 496, "usd": 8, "vdp": 496, "aed": 8, "ie": 36, "te": 20, "sbd": 8, "pvd": 496, "lvd": 424, "pd": 496, "iuvd": 496,
                   "fsd": 496, "avdp": 496, "lvid": 118, "fe": 160, "efe": 200, "use": 24, "sparing": 40}.get(name, 0)
            struct.pack_into("<HHBBHHHI", new, 0, tu.TAGGED[name], version, 0, 0, serial, 0, crc, loc)
            new = self.edited(new, name, edits)
            self.write(off, self.retag(new, tag))

    def do_copy(self, where, to, tag, count=1):
        (src, d, _, _), (off, _, _, loc) = self.places(where)[0], self.places(to)[0]
        if count > 1:
            if tag:
                raise Usage("copy: --count copies the blocks as they are, without --tag")
            self.write(off, self.read(src, count * self.bs()))
            return
        d = bytearray(d)
        if tag:
            struct.pack_into("<I", d, 12, loc)
            self.retag(d, tag)
        self.write(off, d)

    def do_zero(self, where, count):
        for off, d, _, _ in self.places(where):
            self.write(off, bytes(len(d) * count))

    def file_write(self, e, offset, data):
        """Bytes into a file's data where it lies; only recorded or in-ICB data."""
        v, bs = self.v, self.bs()
        if e["form"] == 3:
            if offset + len(data) > e["ad_length"]:
                raise Missing("past the data in the ICB")
            self.write(v.physical(e["block"], e["part"]) * bs + e["ads_at"] + offset, data)
            return
        at = 0
        for t, ln, blk, p in e["extents"]:
            cap = (ln + bs - 1) // bs * bs
            while data and at <= offset < at + cap:
                if t != 0:
                    raise Missing(f"byte {offset} lies in an extent of type {t}")
                k = offset - at
                n = min(len(data), bs - k % bs)
                self.write(v.physical(blk + k // bs, p) * bs + k % bs, data[:n])
                offset, data = offset + n, data[n:]
            at += cap
        if data:
            raise Missing(f"byte {offset} has no block")

    def do_data(self, path, offset, data):
        self.file_write(self.named(path), offset, data)

    def fe(self, path):
        e = self.v.vat["entry"] if path == "vat" else self.named(path)
        if e["name"] not in ("fe", "efe"):
            raise Missing(f"{path}: {e['name']}")
        return e, self.v.physical(e["block"], e["part"]) * self.bs(), bytearray(e["data"])

    @staticmethod
    def put_area(d, at, new, e):
        """The bytes of an entry from `at` on become `new`; what they leave of the old area is zeroed, what lies behind it stays (see mark)"""
        new += bytes(max(0, e["ads_at"] + e["ad_length"] - at - len(new)))
        d[at:at + len(new)] = new

    def crc_all(self, d, name):
        """The CRC length covers the fixed part, attributes and descriptors, as the driver writes it."""
        fixed = {"fe": 176, "efe": 216}[name]
        struct.pack_into("<H", d, 10, fixed - 16 + tu.get(d, name, "ea_length") + tu.get(d, name, "ad_length"))

    def do_ads(self, path, tag, form, size, specs, split=None, aed=None, per=None, loop=None):
        e, off, d = self.fe(path)
        name, bs = e["name"], self.bs()
        f = FORMS[form] if form else e["form"]
        if f not in STEP:
            raise Usage("--form short, long or extended")
        ads = []
        for s in specs:
            p = [number(x) for x in s.split(":")]
            if not 3 <= len(p) <= 4:
                raise Usage(f"SPEC TYPE:BYTES:BLOCK[:PART]: {s}")
            ads.append((*p[:3], p[3] if len(p) > 3 else e["part"]))
        if split:
            if specs or split % bs or e["form"] not in STEP:
                raise Usage("--split: whole blocks, no SPEC, and a file whose data is not in the ICB")
            ads = [(t, min(split, ln - k), blk + k // bs if t != 2 else blk, p) for t, ln, blk, p in e["extents"] for k in range(0, ln, split)]

        def packed(t, n, blk, part):
            word = t << 30 | n
            return struct.pack("<II", word, blk) if f == 0 else struct.pack("<IIH6x", word, blk, part) if f == 1 \
                else struct.pack("<IIIIH2x", word, n, n, blk, part)
        at, step = e["ads_at"], STEP[f]
        room = (len(d) - at) // step
        if len(ads) > room and aed is not None:
            rest, ads = ads[room - 1:], [*ads[:room - 1], (3, bs, aed, e["part"])]
            fit, lists = (bs - 24) // step, []
            while len(rest) > (per or fit):                    # full lists end with the pointer to the next, in the next block
                lists, rest = [*lists, rest[:per or fit - 1]], rest[per or fit - 1:]
            lists.append(rest)
            for k, some in enumerate(lists):
                last = k == len(lists) - 1
                some = some if last and not loop else [*some, (3, bs, aed if last else aed + k + 1, e["part"])]
                body = b"".join(packed(*x) for x in some)
                if 24 + len(body) > bs:
                    raise Usage("the descriptors do not fit one allocation extent")
                self.do_make(f"lb:{e['part']}:{aed + k}", "aed", "both", [f"tag.crc_length={8 + len(body)}", f"ad_length={len(body)}", f"@24={body.hex()}"])
        elif len(ads) > room:
            raise Usage("the descriptors do not fit the block")
        body = b"".join(packed(*x) for x in ads)
        self.put_area(d, at, body, e)
        struct.pack_into("<I", d, tu.LAYOUT[name]["ad_length"][0], len(body))
        flags = tu.get(d, name, "icb.flags") & ~7 | f
        struct.pack_into("<H", d, 34, flags)
        if size is not None:
            struct.pack_into("<Q", d, 56, size)
            if name == "efe":
                struct.pack_into("<Q", d, 64, size)
        self.crc_all(d, name)
        self.write(off, self.retag(d, tag))

    def do_chain(self, path, count, block):
        e, off, d = self.fe(path)
        (b, p), form = e["icb"], ["icb.strategy=4096", "icb.strategy_param=1", "icb.max_entries=2"]
        ie = ["icb.prior=1", *form, "icb.file_type=3"]
        first = self.edited(d, e["name"], form)
        self.write(off, self.retag(first, "both"))
        self.do_make(f"lb:{p}:{b + 1}", "ie", "both", [*ie, f"indirect={self.bs()}:{block}:{p}"])
        for k in range(count):
            n = block + 2 * k
            one = bytearray(first if k < count - 1 else d)
            struct.pack_into("<I", one, 12, n)
            self.write(self.v.physical(n, p) * self.bs(), self.retag(one, "both"))
            if k < count - 1:
                self.do_make(f"lb:{p}:{n + 1}", "ie", "both", [*ie, f"indirect={self.bs()}:{n + 2}:{p}"])

    def do_count(self, files, dirs):
        off, d, _, _ = self.places("lvid")[0]
        at = 80 + 8 * tu.get(d, "lvid", "partitions")
        d = bytearray(d)
        for f, n in (("files", files), ("dirs", dirs)):
            o = at + tu.LAYOUT["lvidiu"][f][0]
            struct.pack_into("<I", d, o, struct.unpack_from("<I", d, o)[0] + n)
        self.write(off, self.retag(d, "both"))
        if not self.v.vat:
            return
        _, voff, vd = self.fe("vat")
        vd = bytearray(self.read(voff, len(vd)))               # the table may have been written by this command
        e = self.v.vat["entry"]
        use = e["data"].find(b"*UDF VAT LVExtension", 0, e["ads_at"])
        if self.v.vat["form"] == "1.50" and use > 0:           # the use area: header checksum, verification number, files, directories
            at = use - 1 + 32 + 10
        elif self.v.vat["form"] == "2.00" and e["form"] == 3:
            at = e["ads_at"] + tu.LAYOUT["vat20"]["files"][0]
        elif self.v.vat["form"] == "2.00":
            _, _, blk, p = e["extents"][0]
            o = self.v.physical(blk, p) * self.bs() + tu.LAYOUT["vat20"]["files"][0]
            self.write(o, b"".join(struct.pack("<I", (x + n) & tu.NONE32) for x, n in zip(struct.unpack("<II", self.read(o, 8)), (files, dirs))))
            return
        else:
            return
        for k, n in enumerate((files, dirs)):
            struct.pack_into("<I", vd, at + 4 * k, (struct.unpack_from("<I", vd, at + 4 * k)[0] + n) & tu.NONE32)
        self.write(voff, self.retag(vd, "both"))

    def do_to_efe(self, path):
        e, off, d = self.fe(path)
        if e["name"] != "fe":
            raise Missing(f"{path}: an extended file entry already")
        new, tail = bytearray(len(d)), bytes(d[176:176 + tu.get(d, "fe", "ea_length") + tu.get(d, "fe", "ad_length")])
        if 216 + len(tail) > len(d):
            raise Usage("attributes and descriptors do not fit behind the longer header")
        for f, (at, kind) in tu.LAYOUT["fe"].items():
            n, to = tu.size_of(kind), tu.LAYOUT["efe"][f][0]
            new[to:to + n] = d[at:at + n]
        new[:36] = d[:36]
        struct.pack_into("<H", new, 0, tu.TAGGED["efe"])
        at = {f: tu.LAYOUT["efe"][f][0] for f in ("object_size", "size", "btime", "mtime")}
        new[at["object_size"]:at["object_size"] + 8] = d[56:64]
        new[at["btime"]:at["btime"] + 12] = new[at["mtime"]:at["mtime"] + 12]
        new[216:216 + len(tail)] = tail
        self.crc_all(new, "efe")
        self.write(off, self.retag(new, "both"))

    def do_to_fe(self, path):
        e, off, d = self.fe(path)
        if e["name"] != "efe":
            raise Missing(f"{path}: a file entry already")
        new, tail = bytearray(len(d)), bytes(d[216:216 + tu.get(d, "efe", "ea_length") + tu.get(d, "efe", "ad_length")])
        for f, (at, kind) in tu.LAYOUT["fe"].items():
            n, of = tu.size_of(kind), tu.LAYOUT["efe"][f][0]
            new[at:at + n] = d[of:of + n]
        new[:36] = d[:36]
        struct.pack_into("<H", new, 0, tu.TAGGED["fe"])
        new[176:176 + len(tail)] = tail
        self.crc_all(new, "fe")
        self.write(off, self.retag(new, "both"))

    # -- the virtual allocation table
    def vat_map(self):
        i = next((i for i, m in enumerate(self.v.maps) if m.get("vat")), None)
        if i is None:
            raise Missing("no virtual allocation table")
        return i, self.v.maps[i]["vat"]

    def do_vat_set(self, n, block):
        _, vat = self.vat_map()
        e, data, ents = vat["entry"], bytearray(vat["data"]), vat["entries"]
        if not -1 <= n < len(ents):
            raise Missing(f"entry {n}: the table has {len(ents)}")
        if n >= 0:
            data[vat["start"] + 4 * n:vat["start"] + 4 * n + 4] = struct.pack("<I", block)
            ents[n] = block
        else:
            at = vat["start"] + 4 * len(ents)
            data[at:at] = struct.pack("<I", block)
            ents.append(block)
        if n >= 0 and e["form"] != 3:
            self.file_write(e, 0, bytes(data))
        elif e["form"] == 3:                                   # in the ICB, under the entry's CRC
            _, off, d = self.fe("vat")
            if e["ads_at"] + len(data) > len(d):
                raise Missing("the table does not fit the ICB any more")
            d[e["ads_at"]:e["ads_at"] + len(data)] = data
            struct.pack_into("<I", d, tu.LAYOUT[e["name"]]["ad_length"][0], len(data))
            struct.pack_into("<Q", d, 56, len(data))
            if e["name"] == "efe":
                struct.pack_into("<Q", d, 64, len(data))
            self.crc_all(d, e["name"])
            self.write(off, self.retag(d, "both"))
        else:
            x = [list(k) for k in e["extents"]]
            if not x or x[-1][1] % self.bs() == 0 or x[-1][1] % self.bs() + 4 > self.bs():
                raise Missing("the last block of the table is full")
            x[-1][1] += 4
            e["extents"] = x
            self.file_write(e, 0, bytes(data))
            self.do_ads("vat", "both", None, len(data), [":".join(map(str, k)) for k in x])
        vat["data"] = bytes(data)

    def do_vat_file(self, name, block, data):
        part, vat = self.vat_map()
        n = len(vat["entries"])                                # before the table takes one more
        self.do_vat_set(-1, block)
        self.file_in_root(name, part, n, data)

    def do_meta_file(self, name, data):
        """The first free block of the metadata partition, by its bitmap file, becomes the entry"""
        v, bs = self.v, self.bs()
        m = next((m for m in v.maps if m["kind"] == "metadata" and m["bitmap"]), None)
        if not m:
            raise Missing("no metadata partition with a bitmap file")
        part, (_, ln, b, p) = v.maps.index(m), m["bitmap"]["extents"][0]
        off = v.physical(b, p) * bs
        d = bytearray(self.read(off, ln))
        n = next((k for k in range(tu.get(d, "sbd", "bits")) if d[24 + k // 8] >> k % 8 & 1), None)
        if n is None or any(self.read(v.physical(n, part) * bs, bs)):
            raise Missing("no free block in the metadata partition")
        d[24 + n // 8] &= ~(1 << n % 8)
        self.write(off, self.retag(d, "both"))
        self.do_set("lvid", "both", [f"free{part}=+4294967295"])
        self.file_in_root(name, part, n, data)

    def file_in_root(self, name, part, n, data):
        """A file with its data in its entry, at block `n` of the root's partition: the entry, the name, the counts"""
        root = self.entry("/")
        kind, d = root["name"], root["data"]
        lv = self.places("lvid")[0]
        uid = max(16, tu.get(lv[1], "lvid", "unique_id"))
        raw = lambda f: f"{f}=hex:" + bytes(d[tu.LAYOUT[kind][f][0]:tu.LAYOUT[kind][f][0] + tu.size_of(tu.LAYOUT[kind][f][1])]).hex()  # noqa: E731
        fixed = {"fe": 176, "efe": 216}[kind]
        self.do_make(f"lb:{part}:{n}", kind, "both", [
            "icb.strategy=4", "icb.max_entries=1", "icb.file_type=5", "icb.flags=3", "permissions=0x1084", "links=1", "checkpoint=1", f"size={len(data)}",
            f"ad_length={len(data)}", f"unique_id={uid}", *map(raw, ("atime", "mtime", "ctime", "impl_ident")),
            *([f"object_size={len(data)}", raw("btime")] if kind == "efe" else []), f"tag.crc_length={fixed - 16 + len(data)}", f"@{fixed}={data.hex()}"])
        self.do_fid_add("/", -1, f"8:{name}", f"{n}:{part}", ["icb.use=hex:0000" + struct.pack("<I", uid).hex()])
        self.do_count(1, 0)
        ld = bytearray(self.places("lvid")[0][1])
        struct.pack_into("<Q", ld, tu.LAYOUT["lvid"]["unique_id"][0], uid + 1)
        self.write(lv[0], self.retag(ld, "both"))

    def do_ea(self, path, tag, impl, app, pad, attrs, at=None):
        e, off, d = self.fe(path)
        name, first = e["name"], {}
        body = b""
        for a in attrs:
            kind, _, rest = a.partition(":")
            if a in ("header", "none"):
                continue
            region = None
            if kind == "raw":
                b = unhex(rest)
            elif kind in ("impl", "app", "implck", "appck"):
                ident, suffix, use = rest.split(":")
                use = unhex(use)
                rid = b"\0" + ident.encode("latin-1").ljust(23, b"\0") + unhex(suffix).ljust(8, b"\0")
                t = 2048 if kind.startswith("impl") else 65536
                use = (bytes(2) if kind.endswith("ck") else b"") + use
                b = bytearray(struct.pack("<IB3xII", t, 1, 48 + len(use), len(use)) + rid + use)
                if kind.endswith("ck"):
                    struct.pack_into("<H", b, 48, sum(b[:48]) & 0xFFFF)
                region = "impl" if t == 2048 else "app"
            else:
                data = unhex(rest)
                b = struct.pack("<IB3xI", number(kind), 1, 12 + len(data)) + data
                region = "impl" if 2048 <= number(kind) < 65536 else "app" if number(kind) >= 65536 else None
            if region:
                first.setdefault(region, 24 + len(body))
            body += bytes(b)
        body += bytes(pad)
        if attrs == ["none"]:
            space = b""
        else:
            head = bytearray(24)
            version = tu.get(d, name, "tag.version")
            struct.pack_into("<HHBBHHHI", head, 0, 0x106, version, 0, 0, tu.get(d, name, "tag.serial"), 0, 8, e["block"] if at is None else at)
            struct.pack_into("<II", head, 16, first.get("impl", tu.NONE32) if impl is None else impl, first.get("app", tu.NONE32) if app is None else app)
            space = bytes(self.retag(head, "both")) + body
        fixed = e["fixed"]
        tail = bytes(d[e["ads_at"]:e["ads_at"] + e["ad_length"]])
        if fixed + len(space) + len(tail) > len(d):
            raise Usage("the attributes and descriptors do not fit the block")
        self.put_area(d, fixed, space + tail, e)
        struct.pack_into("<I", d, tu.LAYOUT[name]["ea_length"][0], len(space))
        self.crc_all(d, name)
        self.write(off, self.retag(d, tag))

    # -- directories
    def rewrite_dir(self, path, change):
        """The directory's descriptors after change(list of dicts), written back into the room it has."""
        e, off, d = self.fe(path)
        bs, v = self.bs(), self.v
        fids = [{"raw": bytearray(x["raw"]), "edits": []} for x in v.fids(e)]
        change(fids, e)
        blocks = [e["block"]] if e["form"] == 3 else [blk + k for t, ln, blk, p in e["extents"] for k in range((ln + bs - 1) // bs)]
        out = b""
        for x in fids:
            raw = x["raw"]
            at = 0 if e["form"] == 3 else len(out) // bs
            if at >= len(blocks):
                raise Missing(f"{path}: no room for the entries in its blocks")
            struct.pack_into("<I", raw, 12, blocks[at])
            struct.pack_into("<H", raw, 10, len(raw) - 16)
            self.retag(raw, "both")
            for f in sorted(x["edits"], key=lambda f: f.startswith("tag.")):
                if not f.startswith("tag."):
                    raw = self.retag(self.edited(raw, "fid", [f]), "both")
                    continue
                if f != "tag.crc=ok":
                    raw = self.retag(bytearray(raw), "checksum") if f == "tag.checksum=ok" else self.edited(raw, "fid", [f])
            x["at"], x["raw"] = len(out), raw
            out += bytes(raw)
        for x in fids:
            if "tag.crc=ok" in x["edits"]:                     # over the length it names, into the next entries
                n = x["at"]
                out = out[:n] + bytes(self.retag(bytearray(out[n:]), "both"))
        size = len(out)
        if e["form"] == 3:
            if e["ads_at"] + size > bs:
                raise Missing(f"{path}: the entries do not fit the ICB")
            self.put_area(d, e["ads_at"], out, e)
            struct.pack_into("<I", d, tu.LAYOUT[e["name"]]["ad_length"][0], size)
        else:
            if size > len(blocks) * bs:
                raise Missing(f"{path}: the entries do not fit its blocks")
            self.file_write(e, 0, out.ljust(max(size, sum(x[1] for x in e["extents"])), b"\0"))
            at, left = e["ads_at"], size
            for k, (t, ln, blk, p) in enumerate(e["extents"]):     # as the driver leaves it: the last extent ends with the data
                cap = (ln + bs - 1) // bs * bs
                n = min(cap, left)
                if k < (e["ad_length"] // STEP[e["form"]]):
                    struct.pack_into("<I", d, at + k * STEP[e["form"]], t << 30 | n)
                elif n != ln:
                    raise Missing(f"{path}: the length of an extent in an allocation extent would change")
                left -= n
        struct.pack_into("<Q", d, 56, size)
        if e["name"] == "efe":
            struct.pack_into("<Q", d, 64, size)
        self.crc_all(d, e["name"])
        self.write(off, self.retag(d, "both"))

    @staticmethod
    def fid_parts(raw):
        liu, lfi = tu.get(raw, "fid", "impl_length"), raw[19]
        return bytes(raw[38:38 + liu]), bytes(raw[38 + liu:38 + liu + lfi]), bytes(raw[38 + liu + lfi:])

    @staticmethod
    def fid_build(raw, use, name, pad):
        n = 38 + len(use) + len(name)
        full = (n + (len(pad) if len(pad) > 3 else 0) + 3) & ~3      # more padding than fills up to 4 bytes makes the entry longer
        out = bytearray(raw[:38]) + use + name + pad[:full - n].ljust(full - n, b"\0")
        out[19] = len(name)
        struct.pack_into("<H", out, 36, len(use))
        return out

    def fid_edit(self, x, edits):
        use, name, pad = self.fid_parts(x["raw"])
        head = x["raw"]
        for f in edits:
            k, _, val = f.partition("=")
            if k == "name":
                name = name_bytes(val)
            elif k == "use":
                use = unhex(val)
            elif k == "padding":
                pad = unhex(val)
            elif k.startswith("tag.") or k in ("name_length", "impl_length"):
                x["edits"].append(f)
            else:
                head = self.edited(head, "fid", [f])
        x["raw"] = self.fid_build(head, use, name, pad)

    def do_fid_add(self, path, index, name, icb, edits):
        if re.fullmatch(r"[0-9a-fxA-FX]+:\d+", icb):
            b, p = (number(x) for x in icb.split(":"))
            uid = 0
        else:
            t = self.entry(icb)
            (b, p), uid = t["icb"], tu.get(t["data"], t["name"], "unique_id") & tu.NONE32

        def change(fids, e):
            raw = bytearray(38)
            struct.pack_into("<HHBBHHHI", raw, 0, 0x101, tu.get(e["data"], "td", "tag.version"), 0, 0, tu.get(e["data"], "td", "tag.serial"), 0, 0, 0)
            struct.pack_into("<HBB", raw, 16, 1, 0, 0)
            struct.pack_into("<IIH", raw, 20, self.v.bs, b, p)
            struct.pack_into("<I", raw, 32, uid)
            x = {"raw": self.fid_build(raw, b"", name_bytes(name), b""), "edits": []}
            self.fid_edit(x, edits)
            fids.insert(len(fids) if index < 0 else index, x)
        self.rewrite_dir(path, change)

    def do_fid_fill(self, path, prefix, count, icb, last):
        b, p = (number(x) for x in icb.split(":"))
        t = self.v.icb(b, p)
        uid = tu.get(t["data"], t["name"], "unique_id") & tu.NONE32

        def change(fids, e):
            del fids[1:]
            for n in range(1, count + 1):
                name = f"{prefix}-{n:03d}"
                raw = bytearray(38)
                struct.pack_into("<HHBBHHHI", raw, 0, 0x101, tu.get(e["data"], "td", "tag.version"), 0, 0, tu.get(e["data"], "td", "tag.serial"), 0, 0, 0)
                struct.pack_into("<HBBIIH2xI", raw, 16, 1, 0, 0, self.v.bs, b, p, uid)
                name = name.ljust(last, "z") if n == count else name
                fids.append({"raw": self.fid_build(raw, b"", name_bytes("8:" + name), b""), "edits": []})
        self.rewrite_dir(path, change)

    def do_fid_change(self, path, index, edits):
        def change(fids, e):
            if not 0 <= index < len(fids):
                raise Missing(f"{path}: {len(fids)} entries")
            if edits is None:
                del fids[index]
            else:
                self.fid_edit(fids[index], edits)
        self.rewrite_dir(path, change)

    # -- space
    def do_space(self, spec, used):
        p, b, n = (number(x) for x in spec.split(":"))
        v = self.v
        if not 0 <= p < len(v.maps) or v.maps[p]["kind"] not in ("type1", "sparable"):
            raise Missing(f"partition {p}: {v.maps[p]['kind'] + ' map, without a bitmap of its own' if 0 <= p < len(v.maps) else 'no such map'}")
        ln, at0 = tu.get(v.maps[p]["pd"], "pd", "unalloc_bitmap")
        if not ln & 0x3FFFFFFF:
            raise Missing(f"partition {p}: its header names no unallocated space bitmap")
        off = v.physical(at0, p) * self.v.bs
        d = self.read(off, self.v.bs)
        nbytes = tu.get(d, "sbd", "bytes")
        d = bytearray(self.read(off, (24 + nbytes + self.v.bs - 1) // self.v.bs * self.v.bs))
        for k in range(b, b + n):
            at, bit = 24 + k // 8, 1 << k % 8
            if k >= tu.get(d, "sbd", "bits") or bool(d[at] & bit) != used:
                raise Missing(f"block {k} is {'not free' if used else 'free already'}")
            d[at] ^= bit
        if tu.get(d, "sbd", "tag.crc_length"):
            self.retag(d, "both")
        self.write(off, d)
        lv = self.places("lvid")[0]
        ld = bytearray(lv[1])
        old = struct.unpack_from("<I", ld, 80 + 4 * p)[0]
        if old != tu.NONE32:
            struct.pack_into("<I", ld, 80 + 4 * p, old - n if used else old + n)
        self.write(lv[0], self.retag(ld, "both"))

    # -- what a reader finds that goes where it must not
    def filled(self, n, what=b"free space, no part of any file"):
        text = b"<" + what + b"> "
        return (text * (n // len(text) + 1))[:n]

    def everything(self):
        """Every file entry that can be reached, those of the partition maps too"""
        v, out, todo, seen = self.v, [], [], set()
        for m in v.maps:
            out += [m[k] for k in ("file", "mirror", "bitmap") if m.get(k)] + ([m["vat"]["entry"]] if m.get("vat") else [])
        if v.fsd:
            todo = [tu.get(v.fsd["data"], "fsd", k)[:3] for k in ("root", "streams")]
        while todo:
            ln, b, p = todo.pop()
            if not ln or (b, p) in seen:
                continue
            seen.add((b, p))
            try:
                e = v.icb(b, p, hidden=True)
            except (tu.Unreadable, ValueError):
                continue
            if e["name"] not in ("fe", "efe") or e.get("problems"):
                continue
            out.append(e)
            if e["name"] == "efe":
                todo.append(tu.get(e["data"], "efe", "streams")[:3])
            if tu.get(e["data"], e["name"], "icb.file_type") in (4, 13):
                try:
                    todo += [x["icb"][:3] for x in v.fids(e)]
                except (tu.Unreadable, ValueError):
                    pass
        return out

    def bitmap(self):
        """(partition map, its number, byte offset of the space bitmap, its bytes) of the partition that has the blocks, or None"""
        m = tu.base_map(self.v)
        if not m or not m["pd"]:
            return None
        ln, at = tu.get(m["pd"], "pd", "unalloc_bitmap")
        if not ln & 0x3FFFFFFF:
            return None
        p = self.v.maps.index(m)
        off = self.v.physical(at, p) * self.bs()
        return m, p, off, self.read(off, ln & 0x3FFFFFFF)

    def do_mark(self):
        v, bs, used = self.v, self.bs(), set()
        for e in self.everything():
            off, d = v.physical(e["block"], e["part"]) * bs, None
            used.add(off // bs)
            end = e["ads_at"] + e["ad_length"]
            d = bytearray(self.read(off, bs))
            if end < bs and not any(d[end:]):
                d[end:] = self.filled(bs - end, b"slack, no part of the entry")
                self.write(off, self.retag(d, "both") if 16 + tu.get(d, "td", "tag.crc_length") > end else d)
            for a in e["aeds"]:
                used.add(a["physical"])
            for t, ln, b, p in e["extents"]:
                if t == 2 or not ln:
                    continue
                last = 0
                for k in range(-(-ln // bs)):
                    last = v.physical(b + k, p)
                    used.add(last)
                if t == 0 and ln % bs and not any(self.read(last * bs + ln % bs, bs - ln % bs)):
                    self.write(last * bs + ln % bs, self.filled(bs - ln % bs, b"slack, no part of the file"))
        m, got = tu.base_map(v), self.bitmap()
        if not m or m.get("start") is None:
            return
        start = m["start"]
        last = self.disk.size // bs - 256                      # the anchors and a virtual allocation table lie behind it
        run = 99
        for k in range(min(m["blocks"], max(0, last - start))):
            if got:
                bits = got[3][24 + k // 8] if 24 + k // 8 < len(got[3]) else 0
                free = bool(bits >> k % 8 & 1) and start + k not in used
            else:
                free = start + k not in used
            run = run + 1 if free else 0
            if 0 < run <= 16 and not any(self.read((start + k) * bs, bs)):
                self.write((start + k) * bs, self.filled(bs))

    def free_run(self, n, align=1):
        """The highest run of n free zeroed blocks of the partition, now marked used"""
        m, p, _, d = self.bitmap() or (None,) * 4
        if not m:
            raise Missing("no space bitmap: no place for another copy")
        for a in range((m["blocks"] - n) // align * align, 0, -align):
            if all(d[24 + k // 8] >> k % 8 & 1 for k in range(a, a + n)) and not any(self.read((m["start"] + a) * self.bs(), n * self.bs())):
                self.do_space(f"{p}:{a}:{n}", True)
                return a, p
        raise Missing(f"no {n} free blocks in a row")

    def other_root(self, root, file, part, offs):
        """The bytes of a root directory at block `root` that holds only the file `other`, whose entry is at block `file`; both written to `offs`"""
        e = self.entry("/")
        kind, fixed, bs = e["name"], {"fe": 176, "efe": 216}[e["name"]], self.bs()
        serial, version = (tu.get(e["data"], "td", k) for k in ("tag.serial", "tag.version"))

        def fid(chars, name, at, uid):
            d = bytearray(struct.pack("<HHBBHHHI", 257, version, 0, 0, serial, 0, 0, root) + struct.pack("<HBBIIH2xIH", 1, chars, len(name), bs, at, part, uid, 0) + name)
            d += bytes(-len(d) % 4)
            struct.pack_into("<H", d, 10, len(d) - 16)
            return bytes(self.retag(d, "both"))
        lv = self.places("lvid")[0]
        if tu.get(lv[1], "lvid", "unique_id") <= 16:
            self.do_set("lvid", "both", ["unique_id=17"])
        for off, loc, ftype, data, uid in ((offs[0], root, 4, fid(10, b"", root, 0) + fid(0, b"\x08other", file, 16) if root is not None else b"", 0),
                                           (offs[1], file, 5, b"A reader that shows this file followed the wrong copy.\n", 16)):
            if loc is None:
                continue
            d = bytearray(e["data"][:fixed]) + data
            d += bytes(bs - len(d))
            struct.pack_into("<I", d, 12, loc)
            edits = [f"icb.file_type={ftype}", "icb.flags=3", "links=1", f"size={len(data)}", "blocks=0", f"unique_id={uid}", "ea_length=0", f"ad_length={len(data)}"]
            d = self.edited(d, kind, edits + ([f"object_size={len(data)}", "streams=0:0:0"] if kind == "efe" else []) + ([f"permissions={0x1084}"] if ftype == 5 else []))
            self.crc_all(d, kind)
            self.write(off, self.retag(d, "both"))

    def do_spare_file(self, name, block, count):
        """A new file in the root, its entry at BLOCK and its COUNT blocks behind it, every block remapped by the first COUNT entries of
        the sparing tables: the spare blocks hold the content, the blocks' own places the mark's text. Packets of one block."""
        bs, block, count = self.bs(), number(block), number(count)
        m = next((m for m in self.v.maps if m["kind"] == "sparable"), None)
        if not m or m["packet"] != 1:
            raise Missing("a sparable partition with packets of one block is needed")
        table = m["spare"][0]["entries"]
        if count > len(table) or any(x[0] != tu.NONE32 for x in table):
            raise Missing("too few spare blocks are unused")
        part = self.v.maps.index(m)
        self.do_space(f"{part}:{block}:{count + 1}", True)
        root = self.entry("/")
        kind, d = root["name"], root["data"]
        lv = self.places("lvid")[0]
        uid = max(16, tu.get(lv[1], "lvid", "unique_id"))
        raw = lambda f: f"{f}=hex:" + bytes(d[tu.LAYOUT[kind][f][0]:tu.LAYOUT[kind][f][0] + tu.size_of(tu.LAYOUT[kind][f][1])]).hex()  # noqa: E731
        fixed, size = {"fe": 176, "efe": 216}[kind], count * bs
        self.do_make(f"lb:{part}:{block}", kind, "both", [
            "icb.strategy=4", "icb.max_entries=1", "icb.file_type=5", "icb.flags=0", "permissions=0x1084", "links=1", "checkpoint=1", f"size={size}",
            f"blocks={count}", "ad_length=8", f"unique_id={uid}", *map(raw, ("atime", "mtime", "ctime", "impl_ident")),
            *([f"object_size={size}", raw("btime")] if kind == "efe" else []), f"tag.crc_length={fixed - 16 + 8}",
            f"@{fixed}={struct.pack('<II', size, block + 1).hex()}"])
        edits = []
        for k in range(count):
            self.write(table[k][1] * bs, self.filled(bs, f"block {k} of the file, as the spare block holds it".encode()))
            self.write((m["start"] + block + 1 + k) * bs, self.filled(bs, b"the block's old place, no part of any file"))
            edits.append(f"entry{k}.original={block + 1 + k}")
        for i in range(len(m["locations"])):
            self.do_set(f"sparing:{i}", "both", edits)
        self.do_fid_add("/", -1, f"8:{name}", f"{block}:{part}", ["icb.use=hex:0000" + struct.pack("<I", uid).hex()])
        self.do_count(1, 0)
        ld = bytearray(self.places("lvid")[0][1])
        struct.pack_into("<Q", ld, tu.LAYOUT["lvid"]["unique_id"][0], uid + 1)
        self.write(lv[0], self.retag(ld, "both"))

    def do_other(self, what, arg=None, table="0", part="0"):
        v, bs = self.v, self.bs()
        if what in ("fsd", "root", "file"):
            loc, at, part = number(arg), number(table), number(part)
            skip = {"fsd": 2, "root": 0, "file": -2}[what]     # the root lies two blocks behind the file set descriptor, the file two behind the root
            self.other_root(None if what == "file" else loc + skip, loc + skip + 2, part, [(at + skip) * bs, (at + skip + 2) * bs])
            if what == "fsd":
                fsd = bytearray(v.fsd["data"])
                struct.pack_into("<I", fsd, 12, loc)
                self.write(at * bs, self.retag(self.edited(fsd, "fsd", [f"root={bs}:{loc + 2}:{part}", "streams=0:0:0", "logical_volume_ident=8:Other"]), "both"))
            return
        if what in ("vds", "main"):
            a, p = self.free_run(3)
            at = [v.physical(a + k, p) * bs for k in range(3)]
            self.other_root(a + 1, a + 2, p, at[1:])
            fsd = bytearray(v.fsd["data"])
            struct.pack_into("<I", fsd, 12, a)
            fsd = self.edited(fsd, "fsd", [f"root={bs}:{a + 1}:{p}", "streams=0:0:0", "logical_volume_ident=8:Other"])
            self.write(at[0], self.retag(fsd, "both"))
            for k, x in enumerate(v.sequences["main"]["seq"]):
                n = number(arg) + k if what == "vds" else x["block"]
                d = bytearray(x["data"])
                struct.pack_into("<I", d, 12, n)
                d = self.edited(d, x["name"], {"pvd": ["volume_ident=8:Other"], "lvd": ["logical_volume_ident=8:Other", f"fsd={bs}:{a}:{p}"]}.get(x["name"], []))
                self.write(n * bs, self.retag(d, "both"))
        elif what == "meta":
            m = next((m for m in v.maps if m["kind"] == "metadata"), None)
            if not m or not m["file"] or v.maps[self.entry("/")["part"]] is not m:
                raise Missing("no metadata partition that holds the root directory")
            e, part = m["file"], v.maps.index(m)
            d, place, n = bytearray(e["data"]), [], 0
            for i, (t, ln, b, p) in enumerate(e["extents"]):
                k = -(-ln // bs)
                to, _ = self.free_run(k, m.get("align_unit") or 32)
                body = self.read(v.physical(b, p) * bs, k * bs)
                self.write(v.physical(to, p) * bs, body)
                place += [v.physical(to + j, p) for j in range(k)]
                struct.pack_into("<I", d, e["ads_at"] + 8 * i + 4, to)
            root = self.entry("/")["block"]
            file = next(k for k in range(root + 1, len(place)) if not any(self.read(place[k] * bs, bs)))
            self.write(v.physical(e["block"], e["part"]) * bs, self.retag(d, "both"))
            self.other_root(root, file, part, [place[root] * bs, place[file] * bs])
        elif what == "sparing":
            m = next((m for m in v.maps if m["kind"] == "sparable"), None)
            e = self.named(arg)
            if not m or e["form"] == 3:
                raise Missing("no sparing table, or the file's data is in its entry")
            t, ln, b, p = e["extents"][0]
            size, count = m["packet"], -(-ln // bs)
            packet = b & ~(size - 1)
            if b - packet + count > size:
                raise Missing("the file's data is in two packets")
            free = [x for x in m["spare"][0]["entries"] if x[0] == tu.NONE32]
            if len(free) < 2 or len(free) != len(m["spare"][0]["entries"]):
                raise Missing("two spare packets, none in use, are needed")
            right, wrong = free[0][1], free[1][1]
            body = self.read((m["start"] + packet) * bs, size * bs)
            self.write(right * bs, body)
            at = (b - packet) * bs
            for off, text in ((wrong * bs, b"other data, reached through the wrong table"), ((m["start"] + packet) * bs, b"the packet's old place, no part of any file")):
                self.write(off, body[:at] + self.filled(count * bs, text) + body[at + count * bs:])
            for i in range(len(m["locations"])):
                first, second = (wrong, right) if i == number(table) else (right, wrong)
                self.do_set(f"sparing:{i}", "both", [f"entry0.original={packet}", f"entry0.mapped={first}", f"entry1.mapped={second}"])
        else:
            raise Usage("other vds BLOCK, main, meta, sparing PATH [N], or fsd, root or file LOCATION SECTOR [PART]")


def options(args, names):
    """({option: value}, the rest)"""
    out, rest = {}, []
    it = iter(args)
    for a in it:
        if a.startswith("--") and a[2:] in names:
            out[a[2:]] = next(it, None)
            if out[a[2:]] is None:
                raise Usage(f"{a} without a value")
        elif a.startswith("--"):
            raise Usage(f"unknown option {a}")
        else:
            rest.append(a)
    return out, rest


def need_tag(o):
    if o.get("tag") not in ("crc", "checksum", "both", "none"):
        raise Usage("--tag crc, checksum, both or none: what is recomputed has to be said")
    return o["tag"]


def main(argv):
    if len(argv) < 2 or argv[0] in ("-h", "--help"):
        print(__doc__)
        return 0 if argv and argv[0] in ("-h", "--help") else 2
    img, cmd, args = argv[0], argv[1], argv[2:]
    ed = Editor(img)
    args = [re.sub(r"\[((?:ad|lb|sector|path|next|aed|streams?|sysstreams?|fsd|vat|space|meta)\b[^\]]*)\]", ed.number_of, x) for x in args]
    if cmd == "show" and len(args) == 1:
        ed.do_show(args[0])
        return 0
    if cmd in ("set", "make", "copy"):
        o, a = options(args, ("tag", "count") if cmd == "copy" else ("tag",))
        if cmd == "set" and len(a) >= 1:
            ed.do_set(a[0], need_tag(o), a[1:])
        elif cmd == "make" and len(a) >= 2:
            ed.do_make(a[0], a[1], need_tag(o), a[2:])
        elif cmd == "copy" and len(a) == 2:
            ed.do_copy(a[0], a[1], need_tag(o) if "tag" in o else None, number(o.get("count", "1")))
        else:
            raise Usage(f"{cmd}: see --help")
    elif cmd == "zero" and args:
        ed.do_zero(args[0], number(args[1]) if len(args) > 1 else 1)
    elif cmd == "data" and len(args) == 3:
        ed.do_data(args[0], number(args[1]), unhex(args[2]))
    elif cmd == "ads" and args:
        o, a = options(args, ("tag", "form", "size", "split", "aed", "per", "loop"))
        ed.do_ads(a[0], need_tag(o), o.get("form"), number(o["size"]) if "size" in o else None, a[1:], *[number(o[k]) if k in o else None for k in ("split", "aed", "per", "loop")])
    elif cmd == "chain" and len(args) == 3:
        ed.do_chain(args[0], number(args[1]), number(args[2]))
    elif cmd == "count" and len(args) == 2:
        ed.do_count(number(args[0]), number(args[1]))
    elif cmd == "to-efe" and len(args) == 1:
        ed.do_to_efe(args[0])
    elif cmd == "to-fe" and len(args) == 1:
        ed.do_to_fe(args[0])
    elif cmd == "vat-set" and len(args) == 2:
        ed.do_vat_set(number(args[0]), number(args[1]))
    elif cmd == "vat-file" and len(args) == 3:
        ed.do_vat_file(args[0], number(args[1]), unhex(args[2]))
    elif cmd == "meta-file" and len(args) == 2:
        ed.do_meta_file(args[0], unhex(args[1]))
    elif cmd == "ea" and len(args) > 1:
        o, a = options(args, ("tag", "impl", "app", "pad", "at"))
        ed.do_ea(a[0], need_tag(o), *[number(o[k]) if k in o else None for k in ("impl", "app")], number(o.get("pad", "0")), a[1:], number(o["at"]) if "at" in o else None)
    elif cmd == "fid-add" and len(args) >= 4:
        ed.do_fid_add(args[0], number(args[1]), args[2], args[3], args[4:])
    elif cmd == "fid-fill" and len(args) == 5:
        ed.do_fid_fill(args[0], args[1], number(args[2]), args[3], number(args[4]))
    elif cmd == "fid-remove" and len(args) == 2:
        ed.do_fid_change(args[0], number(args[1]), None)
    elif cmd == "fid-set" and len(args) >= 3:
        ed.do_fid_change(args[0], number(args[1]), args[2:])
    elif cmd == "mark" and not args:
        ed.do_mark()
    elif cmd == "other" and 1 <= len(args) <= 4:
        ed.do_other(*args)
    elif cmd == "spare-file" and len(args) == 3:
        ed.do_spare_file(*args)
    elif cmd in ("take", "give") and len(args) == 1:
        ed.do_space(args[0], cmd == "take")
    else:
        raise Usage(f"{cmd}: see --help")
    ed.commit()
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except (Missing, tu.Unreadable, OSError) as x:
        print(f"udfedit: {x}", file=sys.stderr)
        sys.exit(1)
    except (Usage, ValueError, KeyError, struct.error) as x:
        print(f"udfedit: {x}", file=sys.stderr)
        sys.exit(2)
