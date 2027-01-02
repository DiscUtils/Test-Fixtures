#!/usr/bin/env python3
"""Every listing against the stored disk: listing-check.py [SLUG...]   In WSL, from the repository root, with CORPUS_IMAGE_STORE as build-disk.sh sets it.

The stored image is unpacked and read from the raw bytes, its log replayed in memory only, so nothing that a driver writes at a mount is in the answer. Compared: free blocks, block
count and size, label, UUID, format, hash, whether the log waits; of each name its type, mode, owner, links, size, three times, object, blocks, generation, device number, link
target and names of attributes; and the names themselves. What expect.tsv corrects in a listing, or gives in its place, is put in first. One line per difference; exit 1 with any.
Python 3.9+, standard library only."""
import json
import os
import re
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
sys.path.insert(0, str(HERE))
import reiserread as rr  # noqa: E402
import stored  # noqa: E402

KINDS = {"char": "chardev", "block": "blockdev"}


def seconds(t):
    return None if t is None else int(datetime.fromisoformat(t[:19]).replace(tzinfo=timezone.utc).timestamp())


def name(b):
    """A path of the disk as the listing writes it."""
    return b.decode("utf-8", "surrogateescape")


def objects(vol):
    """{path in bytes: [(Obj or error, its folder)]}, by the names of the disk."""
    out, todo, root = {}, [(b"", vol.stat(rr.ROOT), ())], vol.stat(rr.ROOT)
    out[b"/"] = (root, None)
    while todo:
        path, folder, above = todo.pop()
        try:
            names = list(vol.entries(folder))
        except rr.Bad:
            continue
        for e in names:
            if e.name in (b".", b"..") or e.key == vol.priv and not path:
                continue
            at = path + b"/" + e.name
            try:
                found = vol.look(folder, e.name)
                o = vol.stat(found.key)
            except (rr.Bad, AttributeError) as x:
                out[at] = (x, folder)
                continue
            out[at] = (o, folder)
            if o.kind == "dir" and o.id not in above:
                todo.append((at, o, above + (o.id,)))
    return out


def raw_path(x):
    p = x["path"].encode("utf-8", "surrogateescape")
    if x.get("path_raw"):
        return bytes.fromhex(x["path_raw"])
    return p[:p.rindex(b"/") + 1] + bytes.fromhex(x["name_raw"]) if x.get("name_raw") else p


def used(o, bs):
    """st_blocks as the driver makes it of sd_blocks (inode.c to_real_used_space)."""
    if o.kind in ("dir", "symlink"):
        return (o.size + 44) >> 9
    return (-(-o.size // bs) * 4 + 44 + (o.blocks << 9)) >> 9


def entry(x, o, vol):
    """(field, listing, disk) of what differs."""
    def pair(k, a, b):
        if a is not None and a != b:
            yield k, a, b
    yield from pair("type", x.get("type"), KINDS.get(o.kind, o.kind))
    if x.get("mode_octal"):
        yield from pair("mode", int(x["mode_octal"], 8), o.mode)
    if x.get("owner"):
        yield from pair("owner", (x["owner"]["uid"], x["owner"]["gid"]), (o.uid, o.gid))
    yield from pair("nlink", x.get("nlink"), o.nlink)
    yield from pair("size", x.get("size"), o.size)
    for k in ("atime", "mtime", "ctime"):
        t = getattr(o, k)
        yield from pair(k, seconds(x.get(k)), t if not x.get(k, "").startswith("19") else t - (1 << 32)) if x.get(k) else ()
        if re.search(r"\.0*[1-9]", x.get(k) or ""):
            yield k, x[k], "whole seconds"
    yield from pair("object", x.get("object"), o.id[1])
    if x.get("reiser3:rdev"):
        d = o.rdev
        yield from pair("device", tuple(x["reiser3:rdev"]), (d >> 8, d & 255) if o.old else (d >> 8 & 0xfff, d & 255 | d >> 12 & 0xfff00))
    if not o.old and o.kind not in ("char", "block"):
        yield from pair("generation", x.get("reiser3:generation"), o.generation)
    if not o.old:
        yield from pair("blocks", x.get("reiser3:blocks"), used(o, vol.s["bs"]))
    if x.get("target") is not None or x.get("target_raw"):
        yield from pair("target", bytes.fromhex(x["target_raw"]) if x.get("target_raw") else x["target"].encode("utf-8", "surrogateescape"), vol.target(o))
    if x.get("xattrs") is not None:
        try:
            disk = {k.decode("utf-8", "surrogateescape") for k, v in vol.xattrs(o).items() if v != []}
        except rr.Bad as e:
            disk = {str(e)}
        have = x["xattrs"]
        yield from pair("attributes", sorted(have if isinstance(have, dict) else [a["name"] for a in have]), sorted(disk))


def check(slug):
    base = REPO / "images" / "reiser3" / slug
    lines = [json.loads(x) for x in open(f"{base}.view.jsonl", encoding="utf-8")]
    head, lines, whose = lines[0]["volume"], lines[1:], "view"
    for r in (x.rstrip("\n").split("\t") for x in open(REPO / "catalog" / "reiser3" / "expect.tsv", encoding="utf-8")):
        if r[0] != slug or r[2] != "right":
            continue
        by = {x["path"]: x for x in lines}
        for c in json.loads(r[3]):
            if c["path"] == "volume":
                head[c["field"]] = c["value"]
            elif "line" in c:
                by[c["path"]], whose = dict(c["line"], path=c["path"]), "expect.tsv"
            else:
                by[c["path"]][c["field"]] = c["value"]
        lines = list(by.values())
    if not lines:
        return slug, 0, [], "refused"
    out = []
    with tempfile.TemporaryDirectory(dir=os.environ.get("TMPDIR", "/var/tmp")) as d:
        man = json.loads(Path(f"{base}.manifest.json").read_text(encoding="utf-8"))
        got = stored.disks(slug, [f"{d}/{i}.img" for i in range(len(man["images"]))])
        vol = rr.Vol([got[i] for i in sorted(got)]).open()
        s = vol.s
        uuid = re.sub(r"(.{8})(.{4})(.{4})(.{4})(.{12})", r"\1-\2-\3-\4-\5", s["uuid"]) if s["uuid"] else None
        disk = {"reiser3:statfs_bfree": s["free_blocks"], "reiser3:statfs_bavail": s["free_blocks"], "reiser3:statfs_bsize": s["bs"],
                "reiser3:statfs_blocks": s["block_count"] - s["bitmaps"] - 1, "label": name(s["label"]) if s["label"] else None, "uuid": uuid,
                "reiser3:format": "3.6" if s["new"] else "3.5", "reiser3:hash": {1: "tea", 2: "rupasov", 3: "r5"}.get(s["hash"])}
        out += [(k, head.get(k), v) for k, v in disk.items() if head.get(k) != v and k in head]
        if "space" in head and head["space"].get("free") != s["free_blocks"] * s["bs"]:
            out.append(("space.free", head["space"].get("free"), s["free_blocks"] * s["bs"]))
        objs, seen = objects(vol), set()
        for x in lines:
            p = raw_path(x)
            seen.add(p)
            o, _ = objs.get(p, (None, None))
            if o is None:
                out.append((name(p), "listed", "no such name"))
            elif isinstance(o, Exception):
                if not x.get("errors"):
                    out.append((name(p), "no error", str(o)))
            else:
                out += [(f"{name(p)} {k}", a, b) for k, a, b in entry(x, o, vol)]
        stopped = tuple(raw_path(x) + b"/" for x in lines if "readdir" in (x.get("errors") or {}))      # the driver stops a listing there, and says so
        out += [(name(p), "not listed", "on the disk") for p in objs if p not in seen and not p.startswith(stopped)]
    return slug, len(lines), out, whose


if __name__ == "__main__":
    slugs = sys.argv[1:] or sorted(p.name[:-11] for p in (REPO / "images" / "reiser3").glob("*.view.jsonl"))
    bad = names = compared = 0
    with ProcessPoolExecutor(8) as pool:
        for slug, n, out, whose in pool.map(check, slugs):
            names, compared, bad = names + n, compared + bool(n), bad + len(out)
            if whose != "view":
                print(f"{slug}: {whose}")
            for k, a, b in out[:12]:
                print(f"{slug}: {k}: listing {a!r}, disk {b!r}".encode("utf-8", "backslashreplace").decode())
            if len(out) > 12:
                print(f"{slug}: {len(out) - 12} more")
    print(f"{compared} of {len(slugs)} listings compared, {names} names, {bad} difference(s)")
    sys.exit(bad > 0)
