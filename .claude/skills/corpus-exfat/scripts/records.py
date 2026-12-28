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


def third(im):
    im.abc()
    im.w("/c.bin", 4096)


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
BASES = {"BOOT-006": ([*FOUR, "-L", "GAP"], "16M", lambda im: im.abc()),
         "BOOT-006-third": ([*FOUR, "-L", "GAP"], "16M", third),
         "BOOT-001": (["mkfs.exfat", "-s", "4096", "-L", "SECTOR"], "64M", sector),
         "BOOT-011": (["mkfs.exfat", "-b", "4096", "-c", "4096"], "1M", lambda im: im.abc()),
         "BITMAP-004": (["mkfs.exfat", "-c", "512", "-L", "CORPUS"], "16M", small_bitmap),
         "DIR-001": ([*FOUR, "-L", "CORPUS"], "16M", full_folder), "DIR-002": ([*FOUR, "-L", "CORPUS"], "16M", two_folders),
         "DIR-004": ([*FOUR, "-L", "CORPUS"], "16M", split_folder), "DIR-008": (["mkfs.exfat", "-L", "CORPUS"], "64M", long_root),
         "GUID-001": ([*FOUR, "-U", GUID], "16M", lambda im: im.abc()), "SET-002": ([*FOUR, "-L", "CORPUS"], "16M", deleted),
         "INV-NAME-006": ([*FOUR, "-L", "GAP"], "16M", dotdot)}
ROOT_COPY = 'copy 4096 bytes of root directory'
# where a record's edit depends on the build, or its checksum word on what it means: (record, element) -> {"edits": more or other edits, "sums": targets}
OTHERS = {("INV-SET-003", 0): {"base": "BOOT-006-third"},      # a sound file behind the one the count reaches
          ("INV-BOOT-008", 0): {"sums": ["main"]},             # the backup region is what the FAT overwrites
          ("INV-BOOT-009", 0): {"literal": ROOT_COPY, "edits": [("sector 4088", "CharacterCount and VolumeLabel@1", 'u8 7 u"OUTSIDE"')]}}


def part(offset, length, identity, at=None):
    return {"offset": offset, "length": length, "kind": "content", "identity": identity, **({} if at is None else {"at": at})}


# what the driver shows of a file whose set, chain or length an edit changed: the design's "content" (None: it is not shown). The steps alone tell what was written
C8, C4 = [part(0, 8192, "/a.bin")], [part(0, 4096, "/b.bin")]
CONTENT = {"inv-chain-003-b0": {"/a.bin": [part(0, 4096, "/a.bin"), part(4096, 4096, "/a.bin", 0)]}, "inv-chain-007-b0": {"/a.bin": []},
           "inv-dir-003-b1": {"/d/first.txt": None}, "inv-dir-006-b0": {"/a.bin": None, "/b.bin": None}, "inv-file-003-b0": {"/b.bin": []},
           "inv-name-002-b0": {"/a.bin": None}, "inv-name-003-b0": {"/a.bin": None}, "inv-name-004-b0": {"/a.bin": None},
           "inv-name-005-b0": {"/a.bin": None, "/b.bin": None}, "inv-name-005-b1": {"/a.bin": None, "/a\\bin": C8}, "inv-name-006-b0": {"/d/ee/x.txt": None},
           "inv-name-007-b0": {"/b.bin": None}, "inv-set-002-b0": {"/a.bin": None}, "inv-set-003-b0": {"/a.bin": None}, "inv-set-004-b0": {"/a.bin": None},
           "inv-set-005-b0": {"/a.bin": None}, "inv-set-008-b0": {"/b.bin": None}, "inv-upcase-002-b0": {"/b.bin": None, "/\u00e9.bin": C4}}


def load():
    out = {}
    for f in ("cases.jsonl", "invariants.jsonl"):
        for line in (CATALOG / f).read_text(encoding="utf-8").splitlines():
            r = json.loads(line)
            if r.get("status") != "retired":
                out[r["id"]] = r
    return out


def routes(r):
    b = r.get("break") or r.get("build")
    return b if isinstance(b, list) else [b]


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


def edits(rid, k, route):
    """The arguments of the field editor for a route's edits."""
    o, out = OTHERS.get((rid.replace("EXFAT-", ""), k), {}), []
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


# the mistakes of the records whose notes do not name one
MISTAKES = {"NAME-002": "decodes each File Name entry by itself, so the pair that lies over two entries becomes two replacement characters",
            "NAME-003": "decodes the name strictly and fails the whole directory for the one name that is no valid UTF-16",
            "NAME-005": "compares the names as they are, or turns ASCII letters only, and does not find the file by its name in another case; or shows a name of three-byte characters wrong",
            "NAME-007": "takes the first set with the right hash and length without comparing the names, and returns the content of the other file",
            "NAME-008": "compares only as many characters as the looked-up name has, or File Name entries, and opens the longer file that comes first"}


def mistake(r):
    """(what a wrong reader does, the right answer) from the record's notes."""
    n = r["notes"]
    m = re.search(r"Mistakes?: (.*?)(?=\s*Right answer|$)", n, re.S)
    a = re.search(r"Right answer[^:]*: (.*)", n, re.S)
    return (m[1].strip() if m else MISTAKES.get(r["id"].replace("EXFAT-", ""), "")), (a[1].strip() if a else "")
