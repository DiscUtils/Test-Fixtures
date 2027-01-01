"""The steps of a design from a build-check recipe (tools/corpus/udf/buildcheck/recipes): what its shell script does on the mounted
volume, as VM steps, and what its edits change, as commands of the field editor. The edits are taken from the bytes: the recipe is run,
its image before the first edit is compared with the one after the last, and each difference becomes a command that names its place
(`path:/f`, `both:lvd`, the third descriptor of a directory). The commands are then run on the image before the edits and must give the
image after them, byte for byte; else Cannot. Used by make-designs.py."""
import contextlib
import io
import os
import re
import shlex
import shutil
import struct
import subprocess
from pathlib import Path

import tally_udf as tu
import udfedit

SHIM = """#!/bin/sh
for i in *.img; do [ -f "$i" ] && [ ! -f "pre/$i" ] && mkdir -p pre && cp --sparse=always "$i" "pre/$i"; done
exec %s "$@"
"""


class Cannot(Exception):
    pass


# -- running a recipe

def run(bc, recipe, folder, table):
    """Runs one HOST recipe of the build check in `folder`: NAME.img after the edits, pre/NAME.img before the first of them (a recipe
    edits with python3, dd or its EDITS). Raises Cannot unless every check of the recipe holds."""
    folder = Path(folder)
    shutil.rmtree(folder, ignore_errors=True)
    folder.parent.mkdir(parents=True, exist_ok=True)
    shim = folder.parent / "shim"
    shim.mkdir(exist_ok=True)
    for t in ("python3", "dd"):
        (shim / t).write_text(SHIM % shutil.which(t))
        (shim / t).chmod(0o755)
    why = bc.writers(recipe, table)
    if why:
        raise Cannot(why)
    rc, said = bc.host_base(recipe, str(folder), {"PATH": f"{shim}:/usr/sbin:/usr/bin:/sbin:/bin", "HOME": "/root", "LANG": "C.UTF-8", "TZ": "UTC"})
    if rc:
        raise Cannot(f"the recipe's script exit {rc}: {said[-200:]}")
    (folder / "pre").mkdir(exist_ok=True)
    for f in folder.glob("*.img"):
        if not (folder / "pre" / f.name).exists():
            subprocess.run(["cp", "--sparse=always", f, folder / "pre" / f.name], check=True)
    if "EDITS" in recipe:
        bad = bc.apply_edits(recipe, str(folder), str(Path(udfedit.__file__).resolve()), str(folder))
        if bad:
            raise Cannot(": ".join(bad))
    verdict = bc.check(str(folder), recipe["CHECKS"], recipe.get("SESSION", {}))
    if verdict[0] != "made":
        raise Cannot(": ".join(verdict))
    (folder / "done").write_text("made")


# -- the edits

class Sim:
    """The image before the edits, changed by one editor command after the other"""

    def __init__(self, img):
        self.img, self.done = str(img), []

    def do(self, *argv):
        argv = [str(a) for a in argv]
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                udfedit.main([self.img, *argv])
        except (udfedit.Missing, udfedit.Usage, tu.Unreadable, struct.error, KeyError, ValueError, IndexError) as x:
            raise Cannot(f"{' '.join(argv)[:90]}: {x}")
        self.done.append(argv)

    def block(self, at, n):
        with open(self.img, "rb") as f:
            f.seek(at)
            return f.read(n)


def runs(a, b, skip=()):
    """[(offset, bytes of b)] where a and b differ, neighbours within 4 bytes in one"""
    out = []
    for i, (x, y) in enumerate(zip(a, b)):
        if x != y and i not in skip:
            if out and i - out[-1][1] <= 4:
                out[-1][1] = i + 1
            else:
                out.append([i, i + 1])
    return [(s, bytes(b[s:e])) for s, e in out]


def edits_of(name, a, b, skip=()):
    """The differences of a structure as EDITs of the editor: a number by its field's name, else by its offset"""
    fields = {}
    for f, (o, kind) in tu.LAYOUT.get(name, {}).items():
        x = tu.get(b, name, f)
        if isinstance(x, int):
            fields[f] = (o, tu.size_of(kind), x)
        elif kind == "ext":
            fields[f] = (o, 8, f"{x[0]}:{x[1]}")
        elif kind == "long":
            fields[f] = (o, 16, f"{x[0]}:{x[1]}:{x[2]}:{x[3].hex()}")
        elif kind[0] == "d":                                   # a text as a whole: it does not depend on the one it replaces
            fields[f] = (o, len(x), "hex:" + x.hex())
    out, named = [], set()
    for f, (o, n, x) in sorted(fields.items(), key=lambda t: (t[1][0], -t[1][1])):
        spot = set(range(o, o + n))
        if a[o:o + n] != b[o:o + n] and not spot & named and not spot & set(skip):
            out.append((o, f"{f}={x}"))
            named |= spot
    out += [(o, f"@{o}={x.hex()}") for o, x in runs(a, b, named | set(skip))]
    return [e for _, e in sorted(out)]


def settle(sim, where, name, at, want):
    """The commands that make the structure at byte `at` what `want` is: with the tag recomputed when that gives it"""
    now = sim.block(at, len(want))
    if now == want:
        return
    tag = {4, 8, 9}
    plain = edits_of(name, now, want, tag)
    if name != "vrs" and any(want[:16]):
        for how in ("both", "checksum", "crc"):
            d = bytearray(want)
            d[4], d[8:10] = now[4], now[8:10]
            with contextlib.suppress(udfedit.Usage, struct.error):
                if bytes(udfedit.Editor.retag(d, how)) == want:
                    sim.do("set", where, "--tag", how, *plain)
                    return
    edits = edits_of(name, now, want)                          # a wrong checksum is wrong by its distance: the right one differs from volume to volume
    if name != "vrs" and any(want[:16]):
        edits = [f"{f}=+{(tu.get(want, 'td', f) - tu.get(now, 'td', f)) % m}" if f in ("tag.checksum", "tag.crc") else e
                 for e in edits for f in [e.partition("=")[0]] for m in [256 if f == "tag.checksum" else 65536]]
    how = "none"
    if name != "vrs" and any(want[:16]) and tu.tag_checksum(want) == want[4]:       # a wrong CRC under a right checksum
        how, edits = "checksum", [e for e in edits if not e.startswith("tag.checksum=")]
    sim.do("set", where, "--tag", how, *edits)


def tree(v):
    """{path: entry} of what the root leads to"""
    out = {}

    def go(path, e, above):
        out[path] = e
        if e["name"] not in ("fe", "efe") or e.get("refused") or tu.get(e["data"], "fe", "icb.file_type") != 4 or e["icb"] in above:
            return
        for x in v.fids(e):
            if not x["chars"] & 12:
                go(path.rstrip("/") + "/" + tu.file_name(x["name"])[0].decode("utf-8", "surrogateescape"), v.icb(x["icb"][1], x["icb"][2]), above | {e["icb"]})
    if v.fsd:
        _, b, p, _ = tu.get(v.fsd["data"], "fsd", "root")
        go("/", v.icb(b, p), set())
    return out


def fid_list(data):
    out, at = [], 0
    while at + 38 <= len(data) and data[at:at + 2] == b"\x01\x01":
        n = (38 + struct.unpack_from("<H", data, at + 36)[0] + data[at + 19] + 3) & ~3
        out.append(data[at:at + n])
        at += n
    if at != len(data):
        raise Cannot(f"the directory is no list of descriptors from byte {at}")
    return out


def name_word(raw):
    return "hex:" + raw.hex() if raw[:1] != b"\x08" or not raw[1:].isalnum() else "8:" + raw[1:].decode()


def directory(sim, path, had, want):
    if len(want) != len(had):
        raise Cannot(f"{path}: {len(had)} entries before the edits, {len(want)} after")
    for i, (x, y) in enumerate(zip(had, want)):
        if x == y:
            continue
        (u1, n1, p1), (u2, n2, p2) = udfedit.Editor.fid_parts(x), udfedit.Editor.fid_parts(y)
        edits = [e for e in edits_of("fid", x[:38].ljust(64, b"\0"), y[:38].ljust(64, b"\0"), {4, 8, 9, 10, 11, 12, 13, 14, 15, 19, 36, 37}) if not e.startswith("tag.crc")]
        edits += [f"name={name_word(n2)}"] if n1 != n2 else []
        edits += [f"use={u2.hex()}"] if u1 != u2 else []
        edits += [f"padding={p2.hex()}"] if p1.ljust(3, b"\0")[:len(p2)] != p2 else []
        sound = bytearray(y)                                   # what the editor would make of its tag
        struct.pack_into("<I", sound, 12, struct.unpack_from("<I", had[0], 12)[0])
        struct.pack_into("<H", sound, 10, len(y) - 16)
        udfedit.Editor.retag(sound, "both")
        for f, o, n in (("tag.crc_length", 10, 2), ("tag.location", 12, 4), ("tag.crc", 8, 2), ("tag.checksum", 4, 1)):
            if o == 4 and any(x.startswith("tag.") for x in edits) and tu.tag_checksum(y) == y[4]:
                edits.append("tag.checksum=ok")
            elif sound[o:o + n] != y[o:o + n]:
                edits.append(f"@{o}={y[o:o + n].hex()}" if not f.startswith("tag.") else f"{f}={int.from_bytes(y[o:o + n], 'little')}")
        sim.do("fid-set", path, i, *edits)


def entry(sim, path, e, post, bs, after, named):
    """The commands for one file entry and, of a directory, its descriptors. `named` takes the blocks its new descriptors name."""
    at, name = e["physical"] * bs, e["name"]
    want = post(at, bs)
    if tu.NAMES.get(tu.get(want, "td", "tag.ident")) != name or name not in ("fe", "efe"):
        return settle(sim, "path:" + path, name, at, want)
    fixed = e["fixed"]
    lea, lad = tu.get(want, name, "ea_length"), tu.get(want, name, "ad_length")
    sane = fixed + lea + lad <= bs
    if sane and want[fixed:fixed + lea] != e["ea"]:
        ea = want[fixed:fixed + lea]
        if not ea:
            sim.do("ea", path, "--tag", "both", "none")
        elif len(ea) >= 24 and ea[:2] == b"\x06\x01":
            impl, app = struct.unpack_from("<II", ea, 16)
            sim.do("ea", path, "--tag", "both", "--impl", impl if impl < 1 << 31 else hex(impl), "--app", app if app < 1 << 31 else hex(app),
                   "raw:" + ea[24:].hex() if len(ea) > 24 else "header")
            made = sim.block(at, bs)                           # the header's serial number is the entry's; a recipe may give it another
            if not tu.tag_problems(ea[:24], tu.get(ea, "td", "tag.location")) and ea[8:24] == made[fixed + 8:fixed + 24]:
                sound = not tu.tag_problems(want, tu.get(want, "td", "tag.location"))
                new = bytearray(want)
                new[fixed:fixed + 24] = made[fixed:fixed + 24]
                want = bytes(udfedit.Editor.retag(new, "both") if sound else new)
                post(at, bs, want)
            settle_part(sim, path, name, at, want, fixed, fixed + lea)
        else:
            raise Cannot(f"{path}: an attribute space without a header")
    if tu.get(e["data"], "fe", "icb.file_type") == 4 and sane:
        def data(read):
            if e["form"] == 3:
                d = read(at, bs)
                n = tu.LAYOUT[name]["ad_length"][0]
                ln = struct.unpack_from("<I", d, n)[0]
                start = fixed + struct.unpack_from("<I", d, tu.LAYOUT[name]["ea_length"][0])[0]
                return d[start:start + ln]
            d = b"".join(read(after.physical(b, p) * bs, (n + bs - 1) // bs * bs) for t, n, b, p in e["extents"] if t == 0)
            return d[:tu.get(read(at, bs), name, "size")]
        had, new = data(sim.block), data(post)
        if had != new:
            with contextlib.suppress(Cannot):
                directory(sim, path, fid_list(had), fid_list(new))
    step = {0: 8, 1: 16, 2: 20}.get(tu.get(want, name, "icb.flags") & 7)
    if step and sane and tu.get(e["data"], "fe", "icb.file_type") != 4:
        was = [e["data"][e["ads_at"] + k:e["ads_at"] + k + step] for k in range(0, e["ad_length"], step)]
        for k in range(fixed + lea, fixed + lea + lad, step):
            ln, blk = struct.unpack_from("<II", want, k + (0 if step < 20 else 8))
            if ln >> 30 == 2:                                  # nothing is recorded there: the number is the record's own
                continue
            if want[k:k + step] not in was and blk and not any(x[4:8] == want[k + 4:k + 8] for x in was if step < 20):
                named.append(blk)
    if step in (8, 16) and sane and (e["form"], e["ad_length"], len(e["ea"])) == (step // 16, lad, lea):
        now, changes = sim.block(at, bs), []                   # by the descriptor's number: right for both forms of file entry
        for k in range(lad // step):
            o = fixed + lea + k * step
            for f, i, n in (("raw", 0, 4), ("block", 4, 4), *([("partition", 8, 2)] if step == 16 else [])):
                if now[o + i:o + i + n] != want[o + i:o + i + n]:
                    changes.append(f"ad{k}.{f}={int.from_bytes(want[o + i:o + i + n], 'little')}")
        if changes:
            sim.do("set", "path:" + path, "--tag", "none" if tu.tag_problems(want, tu.get(want, "td", "tag.location")) else "both", *changes)
    settle(sim, "path:" + path, name, at, want)


def form(image):
    """fe or efe: the kind of the root's entry, None when it cannot be read"""
    with contextlib.closing(tu.Disk(str(image))) as d:
        v = tu.Volume(d)
        if not v.fsd:
            return None
        _, b, p, _ = tu.get(v.fsd["data"], "fsd", "root")
        return v.icb(b, p)["name"]


def settle_part(sim, path, name, at, want, a, b):
    """Bytes a to b of an entry (its attribute space with the header's tag) as they are to be"""
    now = sim.block(at, len(want))
    if now[a:b] != want[a:b]:
        sim.do("set", "path:" + path, "--tag", "both", *[f"@{o + a}={x.hex()}" for o, x in runs(now[a:b], want[a:b])])


def places(v, last):
    """{block: (WHERE, structure name)} of the volume's own descriptors"""
    out = {}
    for n in (256, last - 256, last):
        if v.anchor_at(v.bs, n):
            out[n] = (f"anchor:{'LAST' if n != 256 else 256}{'-256' if n == last - 256 else ''}", "avdp")
    for w in ("main", "reserve"):
        seen = {}
        for r in v.sequences.get(w, {"seq": []})["seq"]:
            i = seen.setdefault(r["name"], 0)
            seen[r["name"]] += 1
            out[r["block"]] = (f"{w}:{r['name']}" + (f":{i}" if i else ""), r["name"])
    for i, r in enumerate(getattr(v, "lvids", None) or []):
        out[r["block"]] = (f"lvid:{i}" if len(v.lvids) > 1 else "lvid", "lvid")
    if v.fsd:
        out[v.fsd["physical"]] = ("fsd", "fsd")
    if v.vat:
        e = v.vat["entry"]
        with contextlib.suppress(tu.Unreadable, KeyError, TypeError):
            out[v.physical(*e["icb"][:2])] = ("vat", e["name"])
    for m in v.maps:
        for i, n in enumerate(m.get("locations") or []) if m["kind"] == "sparable" else []:
            out[n] = (f"sparing:{i}", "sparing")
    return out


COUNTS = {80: 4, 120: 4, 124: 4}                                # the integrity descriptor of one partition: free blocks, files, directories


def relative_counts(cmds, pre):
    """The commands with a small change of a count in the integrity descriptor written as its distance: the design's volume counts more
    files, and has fewer free blocks, than the recipe's"""
    with contextlib.closing(tu.Disk(str(pre))) as disk:
        v = tu.Volume(disk)
        old = udfedit.Editor(str(pre)).places("lvid")[0][1] if v.fsd else b""

    def word(w):
        m = re.fullmatch(r"@(\d+)=([0-9a-f]{2,8})", w)
        if not m or int(m[1]) not in COUNTS or len(old) < 128 or int.from_bytes(old[72:76], "little") != 1:
            return w
        at, new = int(m[1]), bytes.fromhex(m[2])
        was = bytes(old[at:at + 4])
        d = int.from_bytes(new + was[len(new):], "little") - int.from_bytes(was, "little")
        return f"@{at}=+{(d % (1 << 32)).to_bytes(4, 'little').hex()}" if abs(d) < 1000 else w
    return [[c[0], c[1], *map(word, c[2:])] if c[0] == "set" and c[1].split("+")[0] in ("lvid", "sector:lvid") else c for c in cmds]


def derive(pre, post, scratch, same=False):
    """derived() with the objects' entries before the directories that name them, else the other way round. same: the design's volume is
    the recipe's block for block, so a block keeps its number"""
    try:
        return derived(pre, post, scratch, True, same)
    except Cannot as x:
        with contextlib.suppress(Cannot):
            return derived(pre, post, scratch, False, same)
        raise x


def derived(pre, post, scratch, deep, same):
    """The editor's commands (each a list of words, `anchor:LAST` for the last block) that turn image `pre` into image `post`, and the
    absolute blocks they name (commands with such a block hold on a volume of the same shape only)"""
    shutil.copyfile(pre, scratch)
    sim = Sim(scratch)
    a, b = Path(pre).read_bytes(), bytearray(Path(post).read_bytes())
    if len(a) != len(b):
        raise Cannot(f"the edits change the size of the image from {len(a)} to {len(b)} bytes")
    with contextlib.closing(tu.Disk(str(pre))) as disk:
        v = tu.Volume(disk)
        bs = v.bs
        last = len(a) // bs - 1
        changed = [n for n in range(last + 1) if a[n * bs:(n + 1) * bs] != b[n * bs:(n + 1) * bs]]
        own = places(v, last)
        with contextlib.suppress(udfedit.Missing, tu.Unreadable):
            ed = udfedit.Editor(str(pre))
            for k in ("unalloc_bitmap", "unalloc_table", "freed_bitmap", "freed_table"):
                with contextlib.suppress(udfedit.Missing, tu.Unreadable, KeyError):
                    at, _, name, _ = ed.places("space:" + k)[0]
                    own.setdefault(at // bs, ("space:" + k, name))
            ed.disk.close()
        objects = tree(v)
        fixed_places, named = [], []
        words = {}                                             # {(block, partition): what the editor calls it}: entries and extents of the files
        for path, e in objects.items():
            if path != "/" and "]" not in path:
                words.setdefault(tuple(e["icb"][:2]), f"path:{path}")
                for i, (t, ln, blk, p) in enumerate(e.get("extents", []) if e["form"] != 3 else []):
                    for k in range((ln + bs - 1) // bs if t == 0 else 0):
                        words.setdefault((blk + k, p), f"ad:{i}:{path}" + (f"+{k}" if k else ""))
        left = set(changed)

        def after(at, n, new=None):
            if new is not None:
                b[at:at + n] = new
            return bytes(b[at:at + n])
        for path, e in sorted(objects.items(), reverse=deep):
            mine = {e["physical"]} | {v.physical(blk, p) + k for t, n, blk, p in e.get("extents", []) if t == 0 and tu.get(e["data"], "fe", "icb.file_type") == 4
                                      for k in range((n + bs - 1) // bs)}
            if mine & left:
                entry(sim, path, e, after, bs, v, named)
                left -= mine
        # new blocks first, while what they are copies of is as it was; then what is found last from the anchors first
        rank = ("vat", "fsd", "space", "sparing", "lvid", "reserve", "main", "anchor")
        for n in sorted(left, key=lambda n: (1 + rank.index(own[n][0].partition(":")[0]) if n in own else 0, n)):
            at, want = n * bs, bytes(b[n * bs:(n + 1) * bs])
            if at >= 32768 and at < 32768 + 2048 * 32 and n not in own and not any(a[at:at + 2]) | (tu.NAMES.get(tu.get(want, "td", "tag.ident")) is not None and not want[1:6].isalnum()):
                for k in range((at - 32768) // 2048, max((at - 32768) // 2048 + 1, (at + bs - 32768) // 2048)):
                    s = 32768 + 2048 * k
                    now = sim.block(s, 2048)
                    if now != b[s:s + 2048]:
                        sim.do("set", f"vrs:{k}", "--tag", "none", *[f"@{o}={x.hex()}" for o, x in runs(now, b[s:s + 2048])])
                continue
            if n in own:
                where, name = own[n]
                if tu.NAMES.get(tu.get(want, "td", "tag.ident")) != name and sum(x != y for x, y in zip(a[at + 16:at + bs], want[16:])) > 24:
                    where, name = f"sector:{n}", tu.NAMES.get(tu.get(want, "td", "tag.ident"))
                where = where.replace("LAST-256", str(last - 256)).replace("LAST", str(last))
            else:
                where, name = f"sector:{n}", tu.NAMES.get(tu.get(want, "td", "tag.ident"))
            if where.startswith("sector"):
                fixed_places.append(n)
                if not any(want):
                    sim.do("zero", where)
                    continue
                src = [m for m in sorted(own) if m != n and a[m * bs:m * bs + 2] == want[:2] and sum(x != y for x, y in zip(a[m * bs + 16:(m + 1) * bs], want[16:])) < 40]
                src = [m for m in src if sim.block(m * bs, bs) == a[m * bs:(m + 1) * bs]]
                if src:
                    word = own[src[0]][0].replace("LAST-256", str(last - 256)).replace("LAST", str(last))
                    try:
                        sim.do("copy", word, where, "--tag", "both")
                    except Cannot:                             # the sequence no longer leads to it
                        sim.do("copy", f"sector:{src[0]}", where, "--tag", "both")
                elif name in tu.TAGGED and tu.NAMES.get(tu.get(a, "td", "tag.ident", at)) != name:
                    sim.do("make", where, name, "--tag", "both")
            settle(sim, where, name, at, want)
        end = Path(scratch).read_bytes()
        if end != b:
            n = next(i for i in range(len(b)) if end[i] != b[i])
            raise Cannot(f"the commands do not give the recipe's image: byte {n} (block {n // bs}) is {end[n]:02x}, not {b[n]:02x}")
        near = {w: v.sequences[w]["seq"][0]["block"] for w in ("main", "reserve") if v.sequences.get(w, {}).get("seq")}
        if getattr(v, "lvids", None):
            near["lvid"] = v.lvids[0]["block"]
        start = v.maps[0].get("start") if v.maps else None

        inside = {}                                            # blocks of the partition with a name
        if v.fsd:
            f = v.fsd["data"]
            inside = {tu.get(f, "fsd", "streams")[1]: "sysstreams", v.maps[0]["pd"] and tu.get(v.maps[0]["pd"], "pd", "length") - 1: "part",
                      v.fsd["block"]: "fsd", tu.get(f, "fsd", "root")[1]: "root"}

        end = max([tu.get(m["pd"], "pd", "length") for m in v.maps if m.get("pd")] or [last])

        def address(m):
            """FIELD=LENGTH:BLOCK..., where the length is one block or the block one with a name: `<B>`, `<lvid+2>`, `<root>`"""
            ln, n, rest = int(m[2]), int(m[3]), m[4]
            where = str(n)
            if rest:                                           # a block of the partition
                word = words.get((n, int(rest.split(":")[1])))
                where = f"<{inside[n]}>" if n in inside else f"[{word}]" if word else where
                if ln & 0x3FFFFFFF and n not in inside and not word and n <= end:     # one past the partition is past the design's too
                    fixed_places.append(n)
            else:
                k = next((k for k, s in near.items() if s <= n < s + 16), None)
                where = f"<{k}+{n - near[k]}>" if k else where
            return f"{m[1]}={'<B>' if ln == bs else ln}:{where}{rest}"

        def symbol(w):
            m = re.fullmatch(r"(ad\d+\.block)=(\d+)", w)
            word = m and next((x for (n, _), x in sorted(words.items()) if n == int(m[2])), None)
            if word:
                return f"{m[1]}=[{word}]"
            w = re.sub(r"^([a-z_.]+)=(\d+):(\d+)((?::\d+:[0-9a-f]{12})?)$", address, w)
            m = re.fullmatch(r"sector:(\d+)", w)
            if not m:
                return w
            n = int(m[1])
            k = next((k for k, s in near.items() if s <= n < s + 16), None)
            return f"sector:{k}+{n - near[k]}" if k else f"lb:0:{n - start}" if start and n >= start else w
        out = []
        for c in sim.done if not same else ():
            c = [symbol(re.sub(rf"^anchor:{last}$", "anchor:LAST", re.sub(rf"^anchor:{last - 256}$", "anchor:LAST-256", w))) for w in c]
            twin = [w.replace("reserve:", "main:", 1) if w.startswith("reserve:") else w for w in c]
            if twin != c and twin in out:                      # the same change in both sequences
                out[out.index(twin)] = [w.replace("main:", "both:", 1) if w.startswith("main:") else w for w in twin]
                continue
            out.append(c)
        if same:
            return [[re.sub(rf"^anchor:{last}$", "anchor:LAST", re.sub(rf"^anchor:{last - 256}$", "anchor:LAST-256", w)) for w in c] for c in sim.done], []
        said = " ".join(w for c in out for w in c)
        fixed_places += [n for n in named if n <= end and not any(f"[{x}]" in said for (m, _), x in words.items() if m == n)]
        return out, fixed_places


# -- the steps on the mounted volume

NOISE = re.compile(r"mount -t devtmpfs|mkdir -p /tmp|cd /tmp|set -e|cp (?:--sparse=always )?\S*img|/opt/corpus/vm|rm -rf|losetup|EOF$|\$UDFINFO|: *$|mkdir (?:-p )?m$|test |exit ")


def within(word, to):
    """An argument with the paths in its [WHERE]s changed by `to`"""
    return re.sub(r"\[(path:|ad:\d+:)(/[^\]+]*)", lambda m: "[" + m[1] + to(m[2]), word)


def of_image(script, image):
    """The script with its `for` loops written out, without the commands on images other than IMAGE.img"""
    text = re.sub(r"\\\n", " ", script)

    def loop(m):
        out = []
        for word in m[2].split():
            t = m[3]
            for cut, how in ((r"%%:*", word.split(":")[0]), (r"%:*", word.rpartition(":")[0] or word), (r"##*:", word.split(":")[-1]), (r"#*:", word.partition(":")[2] or word)):
                t = t.replace("${" + m[1] + cut + "}", how)
            t = re.sub(rf"\${m[1]}\b|\$\{{{m[1]}\}}", word, t)
            for name, v in re.findall(r"(?:^|[;\n]) *(\w+)=([\w.]+)(?=;|\n)", t):
                t = re.sub(rf"\${name}\b", v, t)
            out.append(t)
        return "\n".join(out)
    text = re.sub(r"for (\w+) in ([^;\n]+); *do\b(.*?)(?:;|\n) *done\b", loop, text, flags=re.S)
    out, other = [], False
    for line in re.split(r"(?<=[\n;])", text):
        names = re.findall(r"([\w-]+)\.img\b", line)
        if "mount -t udf" in line:
            other = bool(names) and image not in names
        if other and "umount" in line:
            other = False
        elif not other and (not names or image in names or not re.match(r"\s*(truncate|\$MKUDFFS|mount)", line)):
            out.append(line)
    return "".join(out)


def vm_phases(script):
    """[(mount options, [command, ...])] of the mounts in a recipe's shell script, a command one of
        ["write", path, size, append]  ["touch"|"mkdir"|"rm"|"rmdir"|"sync", path...]  ["mknod", path, type, major, minor]  ["ln", old, new]
        ["symlink", target, path]  ["truncate", size, path]  ["chmod"|"chown", what, path]
    Paths are those of the volume. Raises Cannot at a line that is none of these; [] when nothing is mounted."""
    text = re.sub(r"\\\n", " ", script)
    m = re.search(r"-- sh -(?:ec|e|c|euc) (['\"])(.*?)(?<!\\)\1", text, re.S)
    text = text[:m.start()] + "\n" + m[2] + "\n" + text[m.end():] if m else text
    text = text.replace('"\\\\0"', "0").replace("'\\\\0'", "0").replace('"\\0"', "0").replace("'\\0'", "0")
    text = re.sub(r"(?s)cat >\S+\.py <<'?(\w+)'?\n.*?\n\1\n", "", text)
    text = re.sub(r"(?s)python3 [^\n]*<<'?(\w+)'?\n.*?\n\1(?:\n|$)", "\n", text)
    out, root = [], None
    for line in re.split(r"[\n;]|&&", text):
        line = re.sub(r"\s+#.*$", "", line.strip())
        if not line or line.startswith("#"):
            continue
        m = re.match(r"mount -t udf(?: -o (\S+))? (\S+) (\S+)$", line)
        if m:
            opts = [o for o in (m[1] or "").split(",") if o not in ("", "loop", "rw")]
            root = m[3].rstrip("/")
            out.append((",".join(opts), []))
            continue
        if line.startswith("umount"):
            root = None
            continue
        if root is None:
            if NOISE.match(line) or re.match(r"truncate|\$MKUDFFS|cp |python3|cat |mkdir|rm ", line) or not out:
                continue
            continue
        if NOISE.match(line):
            continue
        out[-1][1].append(command(line, root))
    return out


def command(line, root):
    def p(word):
        if not (word == root or word.startswith(root + "/")):
            raise Cannot(f"no path on the volume: {line[:80]}")
        return word[len(root):] or "/"
    m = re.match(r"head -c (\d+) /dev/(?:zero|urandom)(?: \| tr \S+ \S+)? ?(>>?) ?(\S+)$", line)
    if m:
        return ["write", p(shlex.split(m[3])[0]), int(m[1]), m[2] == ">>"]
    m = re.match(r": ?> ?(\S+)$", line)
    if m:
        return ["touch", p(shlex.split(m[1])[0])]
    m = re.match(r"(?:echo|printf) (.+?) ?> ?(\S+|\"[^\"$]*\")$", line)
    if m and "$(" not in line:
        text = " ".join(shlex.split(m[1]))
        return ["write", p(shlex.split(m[2])[0]), len(text) + line.startswith("echo"), False]
    m = re.match(r"python3 -c 'open\(((?:b\"[^\"]*\"|[+*\d ])+), ?\"wb\"\)'$", line)
    if m:
        name = eval(m[1], {"__builtins__": {}})                # byte strings, + and * only
        return ["touch", p(name.decode("utf-8", "surrogateescape"))]
    if re.search(r"[|><$`*]", line):
        raise Cannot(f"a line this reader does not know: {line[:80]}")
    w = shlex.split(line)
    if w == ["sync"]:
        return ["sync"]
    if w[0] in ("touch", "mkdir", "rm", "rmdir") and not any(x.startswith("-") for x in w[1:]):
        return [w[0], *map(p, w[1:])]
    if w[0] == "mknod" and len(w) == 5:
        return ["mknod", p(w[1]), *w[2:]]
    if w[:2] == ["ln", "-s"] and len(w) == 4:
        return ["symlink", w[2], p(w[3])]
    if w[0] == "ln" and len(w) == 3:
        return ["ln", p(w[1]), p(w[2])]
    if w[:2] == ["truncate", "-s"] and len(w) == 4:
        return ["truncate", w[2], p(w[3])]
    if w[0] in ("chmod", "chown") and len(w) == 3:
        return [w[0], w[1], p(w[2])]
    raise Cannot(f"a line this reader does not know: {line[:80]}")
