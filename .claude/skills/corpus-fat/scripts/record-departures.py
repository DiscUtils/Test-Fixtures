#!/usr/bin/env python3
"""Holds every design against the `build` of its records: what a record's route puts on the disk, and the image does not have.

    python3 record-departures.py [--all] [--built] [SLUG or pattern ...]

Reads the images that `make-designs.py try --keep` leaves; with --built the stored ones, each unpacked and deleted, and one that is not finished fails. A case (or break) agrees with its record when one of the record's routes is wholly there: each
edit's bytes at the place it names (a boot sector, FSInfo, the first entries of a FAT, one folder entry with all the values, a FAT entry with the value),
or the writer with the options it names. What departs is held against `catalog/fat/departures.tsv` (record, image, why): a line there settles it. What the
script cannot read (a place or a value in words) is a departure too, `by hand`. --all prints the settled ones as well. Exit 1 when one is not settled."""
import fnmatch
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path[:0] = [str(HERE), str(ROOT / "tools/corpus/common")]
import tally_fat as tf  # noqa: E402

WORK, CATALOG = Path("/root/fat-trial"), ROOT / "catalog/fat"
IGNORED = ("--invariant", "-C", "-i", "-v", "::", "-F")


def value(text, size):
    """The bytes that an edit's value names, one alternative each; [] when it is said in words."""
    text = text.strip()
    q = re.match(r'"([^"]*)"', text)
    if q:
        return [q[1].encode("latin-1", "replace").ljust(size)[:size]] if len(q[1]) <= size else []
    text = re.sub(r"\(.*?\)|;.*$", "", text).strip()
    text = re.sub(r"^bytes?\s+", "", text)
    m = re.fullmatch(r"u(8|16le|32le|16|32)\s+(0x[0-9a-fA-F]+|\d+)", text)
    if m:
        n = int(m[2], 0)
        return [n.to_bytes(size, "little")] if n < 1 << 8 * size else []
    if re.fullmatch(r"0x[0-9a-fA-F]+", text) and int(text, 0) < 1 << 8 * size:
        return [int(text, 0).to_bytes(size, "little")]
    if len(text) == size and re.fullmatch(r"[A-Z0-9 .*/-]+", text):
        return [text.encode()]
    m = re.fullmatch(r"([0-9a-fA-F]{2})(?:h)?\s*x\s*(\d+)", text)
    if m:
        return [bytes.fromhex(m[1]) * int(m[2])]
    if re.fullmatch(r"(?:[0-9a-fA-F]{2}\s*)+", text):
        b = bytes.fromhex(text)
        return [b] if len(b) == size else []
    return []


def number(text):
    m = re.match(r"\s*(?:u(?:8|16le|32le)\s+)?(0x[0-9a-fA-F]+|\d+)\b", text)
    return int(m[1], 0) if m else None


class Disk:
    def __init__(self, path):
        self.v = v = tf.Vol(path)
        self.dirs = {}                                         # path -> [32 bytes, ...]
        self.names = {}
        if not v.ok:
            return
        todo, seen = [("", v.root_ref())], set()
        while todo and len(seen) < 3000:
            at, clus = todo.pop(0)
            if clus in seen and clus is not None:
                continue
            seen.add(clus)
            try:
                slots = [e for _, e in v.slots(clus)]
            except Exception:                                  # noqa: BLE001: a folder that no reader walks has no entries to compare
                continue
            self.dirs[at] = slots
            for y in v.live(clus):
                e = y["raw"]
                if e[11] & 16 and not e[11] & 8 and e[:1] != b"." and 2 <= v.start(e) < v.max:
                    todo.append((f"{at}/{tf.shown(y)}", v.start(e)))

    def entries(self, folder):
        own = [e for p, s in self.dirs.items() if (p + "/").startswith(folder + "/") for e in s]
        return own or [e for s in self.dirs.values() for e in s]

    def fat_has(self, copy, want):
        v = self.v
        keep, v_max = [], min(v.max, 70000)
        for n in range(0, v_max):
            try:
                keep.append(self.raw(copy, n))
            except LookupError:
                break
        return want in keep or v.fat32 and want in [x & 0x0FFFFFFF for x in keep]

    def raw(self, copy, n):
        v = self.v
        at = v.fat_at + copy * v.fatlen * v.ss
        if v.bits == 12:
            b = v.rd(at + n * 3 // 2, 2)
            if len(b) < 2:
                raise LookupError
            x = b[0] | b[1] << 8
            return x >> 4 if n & 1 else x & 0xFFF
        w = v.bits // 8
        b = v.rd(at + n * w, w)
        if len(b) < w:
            raise LookupError
        return int.from_bytes(b, "little")

    def fat_bytes(self, copy, off, n):
        v = self.v
        return v.rd((v.b["reserved"] + copy * v.fatlen) * v.ss + off, n)


def width(text):
    """The FAT types that the text of a structure limits an edit to."""
    got = {b for a in re.findall(r"\(([^)]*(?:volume|variant)s? only)\)", text) for b in re.findall(r"12|16|32", a)}
    return got or {"12", "16", "32"}


def route_edits(d, folder, edits):
    """What one route's edits name and the image lacks: [text]."""
    out, groups, v = [], {}, d.v
    for e in edits:
        s, size = e["structure"], e["size"]
        if v.ok and str(v.bits) not in width(s + e["field"]) or v.ok and not v.fat32 and "fsinfo" in s.lower():
            continue
        want = value(e["value"], size)
        what = f"{e['field'][:40]} @{e['offset']} = {e['value'][:60]}"
        low = s.lower()
        if "boot_sector" in low:
            backup = "backup" in low
            at = (v.b.get("backup_sector") or 6) * v.ss if backup else 0
            if backup and not (v.ok and v.fat32):
                continue
            got = v.rd(at + e["offset"], size)
            if not want:
                out.append(f"by hand: boot {what}; the image has {got[:12].hex()}")
            elif got not in want:
                out.append(f"{'backup ' if backup else ''}boot {what}; the image has {got[:12].hex()}")
        elif "fsinfo" in low:
            at = ((v.b.get("info_sector") or 1) + ((v.b.get("backup_sector") or 6) if "backup" in low else 0)) * v.ss
            got = v.rd(at + e["offset"], size)
            if not want:
                out.append(f"by hand: FSInfo {what}; the image has {got[:8].hex()}")
            elif got not in want:
                out.append(f"FSInfo {what}; the image has {got[:12].hex()}")
        elif re.search(r"dir_entry|dir_slot|root_directory_region|data_cluster", low):
            if not want or "data_cluster" in low and not re.search(r"entry|slot|root", low) and size > 32:
                out.append(f"by hand: {s[:50]}: {what}")
            else:
                groups.setdefault(s, []).append((e["offset"], want[0], what))
        elif re.match(r"\W*fat", low):
            copy = 1 if re.search(r"copy 1", low) else 0
            n = number(e["value"])
            m = re.match(r"(?:.*?)(0x[0-9a-fA-F]+)", e["value"]) if n is None else None
            n = int(m[1], 0) if m else n
            if copy and v.ok and v.b["fats"] < 2:
                out.append(f"no second FAT: {what}")
            elif want and "entry" not in low and e["offset"] < 8 and size <= 12:
                got = d.fat_bytes(copy, e["offset"], size)
                if got not in want:
                    out.append(f"FAT {copy} {what}; the image has {got.hex()}")
            elif n is None:
                out.append(f"by hand: FAT {copy} {what}")
            elif v.ok and not d.fat_has(copy, n):
                out.append(f"FAT {copy}: no entry {n:#x}: {what}")
        else:
            out.append(f"by hand: {s[:50]}: {what}")
    if groups:
        have = d.entries(folder)
        for s, parts in groups.items():
            if any(o + len(w) > 32 for o, w, _ in parts):
                out.append(f"by hand: {s[:50]}: {parts[0][2]}")
            elif not any(all(e[o:o + len(w)] == w for o, w, _ in parts) for e in have):
                near = max(have, key=lambda e: sum(e[o:o + len(w)] == w for o, w, _ in parts), default=bytes(32))
                out.append(f"no entry like {s[:44]}: " + "; ".join(f"{t}, nearest {near[o:o + len(w)].hex()}" for o, w, t in parts if near[o:o + len(w)] != w)[:300])
    return out


FIELDS = {"-s": "sec_per_clus", "-S": "sector_size", "-R": "reserved", "-f": "fats", "-r": "root_entries", "-M": "media", "-b": "backup_sector", "-h": "hidden"}


def options(words):
    """[(option, value)] of a command's words, without what every design has."""
    words, out, i = " ".join(map(str, words)).split(), [], 0
    while i < len(words):
        w = words[i].strip(",;:()")
        if re.fullmatch(r"-[A-Za-z]|--[a-z-]+", w) and w not in IGNORED:
            val = words[i + 1].rstrip(",;:)") if i + 1 < len(words) and not words[i + 1].startswith("-") else ""
            out.append((w, "" if "<" in val or "$" in val or val == "::" else val))
        i += 1
    return out


def layout(d, opts):
    """The options of mkfs.fat whose value the boot sector does not have: what a command leaves there says more than how it was called."""
    out, b = [], d.v.b
    for o, val in opts:
        nums = [int(x, 0) for x in re.findall(r"0x[0-9a-fA-F]+|\d+", val)]
        if o in FIELDS and nums and b.get(FIELDS[o]) not in nums:
            out.append(f"{FIELDS[o]} {val}, the image has {b.get(FIELDS[o])}")
        elif o == "-g" and len(nums) == 2 and [b["heads"], b["secs_track"]] != nums:
            out.append(f"heads/sectors {val}, the image has {b['heads']}/{b['secs_track']}")
    return out


def commands(how):
    """The options of the mkfs.fat command lines, and of what `add` adds to them, in a route's words."""
    return [options(m[1].split()) for m in re.finditer(r"(?:mkfs\.fat|\badd)((?:\s+(?:-{1,2}[A-Za-z][a-z-]*|<[^>]*>|0x[0-9a-fA-F]+|\d+(?:/\d+)?|[0-9a-f]{8}|img|IMG)[,;:.]?)+)", how or "")]


def route_writer(x, design, cid, d):
    argv = [s["argv"] for s in design["steps"]] + [s["argv"] for s in design.get("source") or []] + [design["configuration"].get("format") or []]
    w = x["writer"]
    if w == "linux-fat":  # what it did is told in words
        return [] if any(cid in (s.get("case") or []) and s.get("where") != "host" for s in design["steps"]) else ["the driver's work is an edit"]
    mine = [a for a in argv if a and (a[0].rpartition("/")[2] == w or w == "fsck.fat" and "fsck" in a[0])]
    if not mine:
        return [f"{w} is not run"]
    want = options([o for o in x["options"] if isinstance(o, str)])
    if w in ("mkfs.fat", "mkdosfs"):
        return layout(d, want) + [f"{w} {o} is not given" for o, v in want if o in ("--mbr", "-c", "-l", "-A", "--offset") and not any(o in map(str, a) for a in mine)]
    best = None
    for a in mine:
        have = dict(options(a[1:]))
        miss = [f"{w} {o} {v}".rstrip() + (f", the image has {have[o]}" if o in have else ", not given") for o, v in want if o not in have or v and have[o] not in v.split("|")]
        best = miss if best is None or len(miss) < len(best) else best
    return best


def base(d, x):
    """What the format commands in an edit's words leave otherwise, the closest of them: the volume that the edit is made on."""
    got = [layout(d, [o for o in c if o[0] not in ("-s",)]) for c in commands(x.get("how"))]
    return ["base: " + t for t in min(got, key=len)] if got else []


def main():
    args = sys.argv[1:]
    want = [a for a in args if a not in ("--all", "--built")]
    built = "--built" in args
    if built:
        sys.path.insert(0, str(ROOT / "tools/corpus/phase2"))
        import finished
        import fixturelib as fl
    path = CATALOG / "departures.tsv"
    settled = {tuple(x.split("\t")[:2]): x.split("\t")[2] for x in (path.read_text(encoding="utf-8").splitlines()[1:] if path.exists() else [])}
    records = {}
    for f in ("cases", "invariants"):
        for line in (CATALOG / f"{f}.jsonl").read_text(encoding="utf-8").splitlines():
            r = json.loads(line)
            records[r["id"]] = r
    rows = [x.split("\t")[:2] for x in (CATALOG / "fixture-plan.tsv").read_text(encoding="utf-8").splitlines()[1:]]
    if built:
        rows.sort(key=lambda x: x[1])                              # one unpacking for all the cases of an image
    disks, n, bad, used, whole, left = {}, 0, 0, set(), {}, []
    for cid, slug in rows:
        if not slug or slug == "-" or want and not any(fnmatch.fnmatch(slug, w) or fnmatch.fnmatch(cid, w) for w in want):
            continue
        img = WORK / f"{slug}.img"
        if built and slug not in disks:
            disks.clear()
            for old in WORK.glob("built-*.img"):
                old.unlink()
            why = finished.why_not(slug)
            img = WORK / "none" if why else fl.unpack_image(fl.image_dir("fat") / f"{slug}-img0.vhdx", WORK / f"built-{slug}.img")
        elif built:
            img = WORK / f"built-{slug}.img"
        if not img.is_file():
            print(f"{cid} {slug}: no " + ("finished image" if built else "image"))
            bad += 1
            continue
        if slug not in disks:
            disks.clear()
            disks[slug] = Disk(img), json.loads((CATALOG / "designs" / f"{slug}.json").read_text(encoding="utf-8"))
        d, design = disks[slug]
        m = re.fullmatch(r"(.*)-b(\d+)", cid)
        r = records[m[1] if m else cid]
        routes = r.get("build") or r["break"]
        routes = routes if isinstance(routes, list) else [routes]
        if m and r.get("break") and len(routes) > 1:
            routes = [routes[int(m[2])]] if int(m[2]) < len(routes) else routes
        folder = "/cases/" + cid
        got = []
        for x in routes:
            got.append(route_writer(x, design, cid, d) if x.get("by") == "writer" else route_edits(d, folder, x.get("edits") or []) + base(d, x))
        n += 1
        if any(not g for g in got):
            whole.setdefault(cid, set()).add(slug)
            continue
        key = next((k for k in ((cid, slug), (cid, "*")) if k in settled), None)
        used.add(key)
        if key and "--all" not in args:
            continue
        left.append((cid, slug, settled[key] if key else "", got))
    for old in WORK.glob("built-*.img"):
        old.unlink()
    for cid, slug, why, got in left:
        other = sorted(whole.get(cid, ()))
        bad += not why and not other
        print(f"{'variant ' if other else ''}{cid} {slug}" + (f" ({other[0]} is as the record says)" if other else "") + (f" [{why}]" if why else "") + ": " + " || ".join(" | ".join(g)[:420] for g in got))
    print(f"{n} pairs of a record and an image, {bad} depart and are not settled" + ("" if want else f", {len(set(settled) - used)} line(s) of departures.tsv not needed"))
    return bad > 0


if __name__ == "__main__":
    sys.exit(main())
