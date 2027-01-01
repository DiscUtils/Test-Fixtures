"""The catalog's records as steps: the bases that edits name, and the edits of a route as one command of the field editor.

A base is made as its record says, on a volume without /cases (designlib.Image plain=True), so entries and clusters are those of the record.
Python 3.9+, standard library only."""
import json
import re
from pathlib import Path

CATALOG = Path(__file__).resolve().parents[4] / "catalog" / "exfat"
FOUR = ["mkfs.exfat", "-c", "4096"]
GUID = "6B29FC40-CA47-1067-B31D-00DD010662DA"
LONG = "a deleted file with a long name.dat"


def sector(im):
    im.vm("fallocate", "-l", "819200", "$MOUNT/filler")
    im.abc()
    for n in range(1, 7):
        im.w(f"/f{n}.txt", 10 * n)


def small_bitmap(im):
    im.w("/big.bin", 2200000)
    im.w("/a.bin", ranges="0:2048")
    im.w("/b.bin", 512)
    im.w("/a.bin", ranges="2048:2048")


def full_folder(im):
    im.vm("mkdir", "$MOUNT/d")
    im.names("/d", 1, 40, "f%02d")
    im.names("/d", 1, 2, "sixteen-chars-%02d")
    im.vm("mkdir", "$MOUNT/e")
    im.names("/e", 1, 3, "g%d")


def two_folders(im):
    im.vm("mkdir", "$MOUNT/d", "$MOUNT/e")
    im.w("/d/first.txt", 0)


def removed_folder(im):
    """clusters: /d 6, /d/e 7, /d/e/f 8, /d/first.txt 9, /keep.txt 10"""
    im.vm("mkdir", "$MOUNT/d", "$MOUNT/d/e", "$MOUNT/d/e/f")
    im.w("/d/first.txt", 100)
    im.w("/keep.txt", 100)


def split_folder(im):
    im.vm("mkdir", "$MOUNT/d")
    for first, last, more in ((1, 42, "x"), (43, 85, "y"), (86, 87, None)):
        im.names("/d", first, last, "f%02d")
        if more:
            im.w("/" + more, 1)


def long_root(im):
    im.w("/x", 1)
    im.names("", 1, 60, "f%02d")


def deleted(im):
    for n in ("gone.txt", "keep1.txt", LONG, "keep2.txt"):
        im.w("/" + n, 100)
        im.vm("sync")
    im.vm("rm", "$MOUNT/gone.txt", "$MOUNT/" + LONG)


def dotdot(im):
    im.abc()
    im.vm("mkdir", "$MOUNT/d")
    im.w("/d/keep.txt", 100)
    im.vm("mkdir", "$MOUNT/d/ee")
    im.w("/d/ee/x.txt", 100)


# base -> (format command, size, what is written)
BASES = {"EXFAT-VAL-BOOT-006": ([*FOUR, "-L", "GAP"], "16M", lambda im: im.abc()),
         "EXFAT-VAL-BOOT-001": (["mkfs.exfat", "-s", "4096", "-L", "SECTOR"], "64M", sector),
         "EXFAT-VAL-BOOT-011": (["mkfs.exfat", "-b", "4096", "-c", "4096"], "1M", lambda im: im.abc()),
         "EXFAT-VAL-BITMAP-003": (["mkfs.exfat", "-c", "512", "-L", "CORPUS"], "16M", small_bitmap),
         "EXFAT-VAL-DIR-001": ([*FOUR, "-L", "CORPUS"], "16M", full_folder), "EXFAT-VAL-DIR-002": ([*FOUR, "-L", "CORPUS"], "16M", two_folders),
         "EXFAT-VAL-DIR-004": ([*FOUR, "-L", "CORPUS"], "16M", split_folder), "EXFAT-VAL-DIR-008": (["mkfs.exfat", "-L", "CORPUS"], "64M", long_root),
         "EXFAT-VAL-LABEL-001": ([*FOUR, "-U", GUID], "16M", lambda im: im.abc()), "EXFAT-VAL-ENTRY-003": ([*FOUR, "-L", "CORPUS"], "16M", deleted), "EXFAT-GRD-NAME-014": ([*FOUR, "-L", "GAP"], "16M", dotdot),
         "removed folder": ([*FOUR, "-L", "CORPUS"], "16M", removed_folder)}
# where a record's edit depends on the build, or its checksum word on what it means: case -> {"edits": more or other edits, "sums": targets, "base": a base}
OTHERS = {"EXFAT-GRD-DIR-014": {"base": "removed folder"}}


def part(offset, length, identity, at=None):
    return {"offset": offset, "length": length, "kind": "content", "identity": identity, **({} if at is None else {"at": at})}


# what the driver shows of a file whose set, chain or length an edit changed: the design's "content" (None: it is not shown). The steps alone tell what was written
C8, C4 = [part(0, 8192, "/a.bin")], [part(0, 4096, "/b.bin")]
CONTENT = {"exfat-grd-chain-012": {"/a.bin": [part(0, 4096, "/a.bin"), part(4096, 4096, "/a.bin", 0)]}, "exfat-grd-chain-017": {"/a.bin": []},
           "exfat-grd-dir-015": {"/d/first.txt": None}, "exfat-dmg-dir-017": {"/a.bin": None, "/b.bin": None}, "exfat-grd-file-009": {"/b.bin": []},
           "exfat-grd-name-011": {"/a.bin": None}, "exfat-grd-name-012": {"/a.bin": None}, "exfat-val-name-013": {"/a.bin": None, "/a\\bin": C8},
           "exfat-grd-name-014": {"/d/ee/x.txt": None}, "exfat-dmg-name-015": {"/b.bin": None}, "exfat-val-upcase-009": {"/b.bin": None, "/\u00e9.bin": C4}}


def load():
    return {r["id"]: r for r in map(json.loads, (CATALOG / "cases.jsonl").read_text(encoding="utf-8").splitlines())}


def routes(r):
    """The record's routes by field edits."""
    return [b for b in r["build"] if b.get("by") == "field-edit"]


def sums(route):
    """The checksums that `recompute` means: of what the edits touch."""
    if route.get("checksum") != "recompute":
        return []
    out = []
    for e in route["edits"]:
        s, field = e["structure"], e["field"]
        for w in ("main", "backup"):
            if s.startswith(w):
                out.append(w)
        if m := re.search(r"(?:File|Stream Extension|File Name) entry(?: \d+)? of path (/.*)", s):
            out.append("set of path " + m[1])
        if "GUID entry" in s:
            out.append("GUID")
        if s.startswith("up-case") and "EntryType" not in field:
            out.append("up-case")
    return list(dict.fromkeys(out))


def edits(cid, route):
    """The arguments of the field editor for a route's edits."""
    o, out = OTHERS.get(cid, {}), []
    for e in route["edits"]:
        v = str(e["value"])
        if o.get("literal") and len(v) > 1000:
            v = o["literal"]
        out += [e["structure"], f"{e['field'].replace('@', ' ')}@{e['offset']}", v]
    for x in o.get("edits", []):
        out += x
    for t in o.get("sums", sums(route)):
        out += ["--sums", t]
    return out
