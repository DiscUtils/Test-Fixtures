#!/usr/bin/env python3
"""The field editor of FAT images: bytes and fields written by where they are (a path, a slot, a cluster of a chain), nothing else touched: no
checksum, no second copy. A design's host step is `$FATEDIT $IMG COMMAND ...`. An address or a number is worked out on the image as it is
when the command runs; the forms are those of fatvol.py (Vol.addr, Vol.number).

    put ADDR HEX                          bytes: `put bpb+17 f000`, `put slot:/A long name.txt:1+13 38`
    set ADDR+FIELD VALUE                  a field of the boot sector, FSInfo or an entry, in its own width: `set entry:/A.TXT+attr 0x18`
    text ADDR LENGTH TEXT                 TEXT padded with spaces to LENGTH bytes
    fat N VALUE [--copy 0|1|all] [--raw]  FAT entry N (default: every copy). On FAT32 the high four bits stay as they are; --raw writes all 32
    start PATH N                          the first cluster of an entry, both halves
    name PATH NAME                        the 11 bytes of the short name (`README  TXT` or hex:...), and the checksum of its long-name slots
    entry DIR:N NAME ATTR START SIZE [DATE TIME]   a whole short entry in slot N of DIR, or at an address (cluster:N+OFF); dates 0x5821 0x6000 unless given
    lines ADDR LENGTH TEXT                64-byte lines that say TEXT and where they are
    file DIR:N NAME SIZE IDENTITY SEED    a file with the generator's bytes in the first free clusters, its short entry in slot N of DIR
    delete PATH [--keep]                  0xE5 over the entry and its slots, its chain freed in every copy (--keep: left as it is)
    move PATH K N                         the K-th cluster of a chain to the free cluster N: data, links in every copy, the entry, and the . and .. that name it
    grow PATH N [CLUSTER...]              N free clusters more for a chain, filled with zeros
    erase DIR:N COUNT                     0xE5 over the first byte of COUNT slots from slot N on
    count [N]                             FSInfo's free count: that of the free entries, plus N
    clusters N                            the volume has N clusters: the sector count, and the image cut or grown to it
    slots DIR:N LONG SHORT                the long-name slots of LONG for the 11-byte SHORT, from slot N on
    copy ADDR ADDR LENGTH                 bytes from one place to another
    fill ADDR LENGTH BYTE                 one byte, repeated
    stream ADDR LENGTH SEED IDENTITY [AT] the content generator's bytes of IDENTITY from AT on: an old file's data
    fats N COUNT VALUE                    COUNT FAT entries from number N on, in every copy, also behind the last cluster
    rows DIR:N FIRST LAST PATTERN         empty files PATTERN % n in the slots from N on (the 8.3 name as text)
    big DIR:N NAME SIZE IDENTITY SEED OFF:LEN ...   a file of any size whose clusters are all there, in one run from the first free cluster behind
                                          the last one in use; of its data only the ranges are written, the rest stays zeros (holes of the image)
    mark [COUNT]                          text into the slack of every file and into the free clusters that hold zeros, up to COUNT (32) behind the last cluster in
                                          use: each 64-byte line says where it is, so that a reader that comes there shows it
    sectors COUNT                         the image is COUNT sectors of 512 long: cut or grown
Exit 0, 1 when an address leads nowhere, 2 for a wrong call. Python 3.9+, standard library only."""
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from fatvol import BPB, ENTRY, EXT16, EXT32, INFO, Vol, checksum, num, short_text, slot_bytes  # noqa: E402

LINE = 64


def raw_name(text):
    """The 11 bytes of a short name: `NAME.EXT`, 11 characters as they are stored, or hex:..."""
    if text.startswith("hex:"):
        out = bytes.fromhex(text[4:])
    elif len(text) == 11:
        out = text.encode("latin-1")
    else:
        base, _, ext = text.partition(".")
        out = base.encode("latin-1").ljust(8) + ext.encode("latin-1").ljust(3)
    if len(out) != 11:
        raise ValueError(f"not 11 bytes: {text!r}")
    return out


def mark_text(what, at, n):
    """n bytes of lines that say where they are."""
    lines = b"".join(f"{what}, byte {at + i:9d}".encode().ljust(LINE - 1, b".")[:LINE - 1] + b"\n" for i in range(0, n + LINE, LINE))
    return lines[:n]


def mark(v, count, keep=()):
    used = v.table()
    owned = [n for n, x in used.items() if n >= 2 and (x & 0x0FFFFFFF) != v.bad]
    last = max([*owned, 1])
    todo = [v.root_ref()]
    while todo:
        for x in v.live(todo.pop()):
            e = x["raw"]
            start, size = v.start(e), num(e[28:32])
            if short_text(e[:11]) in (".", "..", "") or not start:
                continue
            if e[11] & 0x10:
                todo.append(start)
                continue
            cs = v.chain(start)[0]
            for k in range(size // v.cs, len(cs)) if start not in keep else []:
                a = max(size - k * v.cs, 0)
                if not v.rd(v.cluster(cs[k]) + a, v.cs - a).strip(b"\0"):
                    v.wr(v.cluster(cs[k]) + a, mark_text(f"slack of {short_text(e[:11], 'latin-1')}".encode("ascii", "replace").decode(), k * v.cs + a, v.cs - a))
    for n in range(2, min(last + count + 1, v.max)):
        if n not in used and not v.rd(v.cluster(n), v.cs).strip(b"\0"):
            v.wr(v.cluster(n), mark_text(f"free cluster {n}", 0, v.cs))


def run(v, cmd, a):
    if cmd == "put":
        v.wr(v.addr(a[0]), bytes.fromhex(a[1]))
    elif cmd == "set":
        head, field = a[0].rsplit("+", 1)
        table = INFO if head == "fsinfo" else ENTRY if head.split(":")[0] in ("entry", "dir") else {**BPB, **(EXT32 if v.fat32 else EXT16)}
        n = table[field][1]
        v.wr(v.addr(a[0]), (v.number(a[1]) & ((1 << 8 * n) - 1)).to_bytes(n, "little"))
    elif cmd == "text":
        b = a[2].encode("latin-1").ljust(int(a[1]))
        if len(b) != int(a[1]):
            raise ValueError(f"longer than {a[1]}: {a[2]!r}")
        v.wr(v.addr(a[0]), b)
    elif cmd == "fat":
        flags = a[2:]
        n, val = v.number(a[0]), v.number(a[1])
        which = flags[flags.index("--copy") + 1] if "--copy" in flags else "all"
        for c in range(v.b["fats"]) if which == "all" else [int(which)]:
            v.put(n, val if v.bits != 32 or "--raw" in flags else (v.raw(n, c) & 0xF0000000) | (val & 0x0FFFFFFF), c)
    elif cmd == "start":
        n, at = v.number(a[1]), v.find(a[0])["off"]
        v.wr(at + 26, struct.pack("<H", n & 0xFFFF))
        if v.fat32:
            v.wr(at + 20, struct.pack("<H", n >> 16))
    elif cmd == "name":
        x, new = v.find(a[0]), raw_name(a[1])
        v.wr(x["off"], new)
        for off, _ in x["slots"]:
            v.wr(off + 13, bytes([checksum(new)]))
    elif cmd == "entry":
        date, time = (int(x, 0) for x in (a[5:7] if len(a) > 5 else ("0x5821", "0x6000")))
        start = v.number(a[3])
        v.wr(v.addr("dir:" + a[0] if a[0][0] == "/" else a[0]), raw_name(a[1]) + struct.pack("<BBBHHHHHHHI", int(a[2], 0), 0, 0, time, date, date, start >> 16 if v.fat32 else 0, time, date,
                                                                  start & 0xFFFF, int(a[4], 0)))
    elif cmd == "file":
        sys.path.append(str(Path(__file__).resolve().parents[4] / "tools" / "corpus" / "common"))
        import content
        size, used = int(a[2], 0), v.table()
        cs = [n for n, _ in zip((n for n in range(2, v.max) if n not in used), range(-(-size // v.cs)))]
        if len(cs) * v.cs < size:
            raise LookupError("too few free clusters")
        for k, n in enumerate(cs):
            for c in range(v.b["fats"]):
                v.put(n, cs[k + 1] if k + 1 < len(cs) else v.eoc | 7, c)
            v.wr(v.cluster(n), content.stream(a[4], a[3], k * v.cs, min(v.cs, size - k * v.cs), 2))
        start = cs[0] if cs else 0
        v.wr(v.addr("dir:" + a[0]), raw_name(a[1]) + struct.pack("<BBBHHHHHHHI", 0x20, 0, 0, 0x6000, 0x5821, 0x5821, start >> 16 if v.fat32 else 0, 0x6000, 0x5821, start & 0xFFFF, size))
    elif cmd == "move":
        cs = v.chain(v.folder(a[0]))[0]
        k, n = int(a[1]), v.number(a[2])
        old = cs[k]
        if v.fat(n) or not 2 <= n < v.max:
            raise LookupError(f"cluster {n} is not free")
        x = v.find(a[0])
        v.wr(v.cluster(n), v.rd(v.cluster(old), v.cs))
        for c in range(v.b["fats"]):
            v.put(n, v.raw(old, c), c)
            v.put(old, 0, c)
            if k:
                v.put(cs[k - 1], n, c)
        v.wr(v.cluster(old), mark_text(f"free cluster {old}", 0, v.cs))
        if not k:
            at = [x["off"] if x else None]
            if x and x["raw"][11] & 0x10 or not x:
                own = [n if c == old else c for c in cs]
                here = [v.cluster(c) + i for c in own for i in range(0, v.cs, 32)]
                at += here[:1] if x else []
                for off in here:
                    e = v.rd(off, 32)
                    if e[0] == 0:
                        break
                    if x and e[0] not in (0xE5, 0x2E) and e[11] & 0x10 and not e[11] & 8 and v.start(e):
                        at.append(v.cluster(v.start(e)) + 32)
            for off in [y for y in at if y is not None]:
                v.wr(off + 26, struct.pack("<H", n & 0xFFFF))
                if v.fat32:
                    v.wr(off + 20, struct.pack("<H", n >> 16))
            if not x:
                for s in {0, v.b["backup_sector"]}:
                    v.wr(s * v.ss + 44, struct.pack("<I", n))
    elif cmd == "grow":
        last = v.chain(v.folder(a[0]))[0][-1]
        for i in range(int(a[1])):
            n = v.number(a[2 + i] if len(a) > 2 + i else "free:0")
            for c in range(v.b["fats"]):
                v.put(last, n, c)
                v.put(n, v.eoc | 7, c)
            v.wr(v.cluster(n), bytes(v.cs))
            last = n
    elif cmd == "erase":
        d, k = a[0].rsplit(":", 1)
        for off, _ in v.slots(v.folder(d))[int(k):int(k) + int(a[1])]:
            v.wr(off, b"\xe5")
    elif cmd == "count":
        v.wr(v.addr("fsinfo+free_count"), struct.pack("<I", v.max - 2 - sum(1 for n, x in v.table().items() if 2 <= n < v.max and x & 0x0FFFFFFF) + int(a[0] if a else 0)))
    elif cmd == "clusters":
        total = v.data_at // v.ss + int(a[0]) * v.spc
        v.wr(19, struct.pack("<H", 0 if v.fat32 or total > 0xFFFF else total))
        v.wr(32, struct.pack("<I", total if v.fat32 or total > 0xFFFF else 0))
        if v.fat32 and v.b["backup_sector"]:
            v.wr(v.b["backup_sector"] * v.ss, v.rd(0, 512))
        v.f.truncate(total * v.ss)
    elif cmd == "delete":
        x = v.find(a[0])
        start = v.start(x["raw"])
        if start and "--keep" not in a:
            for n in v.chain(start)[0]:
                for c in range(v.b["fats"]):
                    v.put(n, v.raw(n, c) & 0xF0000000 if v.bits == 32 else 0, c)
        for off in [off for off, _ in x["slots"]] + [x["off"]]:
            v.wr(off, b"\xe5")
    elif cmd == "slots":
        d, k = a[0].rsplit(":", 1)
        n = -(-len(a[1].encode("utf-16-le")) // 26)
        for i in range(n):
            v.wr(v.addr(f"dir:{d}:{int(k) + i}"), slot_bytes(n - i, i == 0, a[1], raw_name(a[2])))
    elif cmd == "copy":
        v.wr(v.addr(a[1]), v.rd(v.addr(a[0]), int(a[2], 0)))
    elif cmd == "fill":
        v.wr(v.addr(a[0]), bytes([int(a[2], 0)]) * int(a[1], 0))
    elif cmd == "lines":
        v.wr(v.addr(a[0]), mark_text(a[2], 0, int(a[1], 0)))
    elif cmd == "stream":
        sys.path.append(str(Path(__file__).resolve().parents[4] / "tools" / "corpus" / "common"))
        import content
        v.wr(v.addr(a[0]), content.stream(a[2], a[3], int(a[4]) if len(a) > 4 else 0, int(a[1], 0), 2))
    elif cmd == "mark":
        paths = a[a.index("--keep") + 1:] if "--keep" in a else []
        mark(v, int(a[0]) if a and a[0].isdigit() else 32, [v.start(v.find(p)["raw"]) for p in paths])
    elif cmd == "fats":
        first = v.number(a[0])
        if first + int(a[1]) > v.room:
            raise LookupError("more entries than the FAT has room for")
        for c in range(v.b["fats"]):
            for n in range(first, first + int(a[1])):
                v.put(n, int(a[2], 0), c)
    elif cmd == "rows":
        d, k = a[0].rsplit(":", 1)
        at = v.slots(v.folder(d))[int(k):]
        for i, n in enumerate(range(int(a[1]), int(a[2]) + 1)):
            v.wr(at[i][0], raw_name(a[3] % n) + struct.pack("<BBBHHHHHHHI", 0x20, 0, 0, 0x6000, 0x5821, 0x5821, 0, 0x6000, 0x5821, 0, 0))
    elif cmd == "big":
        sys.path.append(str(Path(__file__).resolve().parents[4] / "tools" / "corpus" / "common"))
        import content
        size, first = int(a[2], 0), max([1, *v.table()]) + 1
        count = -(-size // v.cs)
        if first + count > v.max:
            raise LookupError("too few clusters behind the last one in use")
        code, w = ("I", 4) if v.bits == 32 else ("H", 2)
        if v.bits == 12:
            raise LookupError("not on FAT12")
        links = struct.pack(f"<{count}{code}", *range(first + 1, first + count), v.eoc | 7)
        for c in range(v.b["fats"]):
            v.wr(v.fat_off(first, c), links)
        for r in a[5:]:
            off, n = (int(x, 0) for x in r.split(":"))
            v.wr(v.cluster(first) + off, content.stream(a[4], a[3], off, n, 2))
        v.wr(v.addr("dir:" + a[0]), raw_name(a[1]) + struct.pack("<BBBHHHHHHHI", 0x20, 0, 0, 0x6000, 0x5821, 0x5821, first >> 16, 0x6000, 0x5821, first & 0xFFFF, size))
    elif cmd == "sectors":
        v.f.truncate(int(a[0]) * 512)
    else:
        raise ValueError(f"no such command: {cmd}")


def main():
    if len(sys.argv) < 3:
        print(__doc__, file=sys.stderr)
        return 2
    v = Vol(sys.argv[1], write=True)
    try:
        run(v, sys.argv[2], sys.argv[3:])
        return 0
    except (LookupError, StopIteration) as e:
        print(f"fatedit {' '.join(sys.argv[2:])[:200]}: {type(e).__name__} {e}", file=sys.stderr)
        return 1
    except (ValueError, IndexError, struct.error) as e:
        print(f"fatedit {' '.join(sys.argv[2:])[:200]}: {type(e).__name__} {e}", file=sys.stderr)
        return 2
    finally:
        v.close()


if __name__ == "__main__":
    sys.exit(main())
