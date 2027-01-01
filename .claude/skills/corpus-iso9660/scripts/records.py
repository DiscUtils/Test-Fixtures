"""The catalog's records as steps: the bases that broken forms are edits of, and the edits of a route as one command of the field editor.

A base is made as its record says, with the files at the root of the disc, so that the records' offsets, places and block numbers hold.
Python 3.10+, standard library only."""
import functools
import json
import re
import struct
from pathlib import Path

from designlib import MKISOFS, XORRISO

CATALOG = Path(__file__).resolve().parents[4] / "catalog" / "iso9660"
PLAIN, RR = [*XORRISO, "--norock"], [*XORRISO]
NOEMU = ["-no-emul-boot", "-boot-load-size", "4"]
DEEP = "/d1/d2/d3/d4/d5/d6/d7/d8"


def two(im):
    im.w("/A.TXT", 100)
    im.w("/AB.TXT", 200)


def files(**sizes):
    def fill(im):
        for n, s in sizes.items():
            im.w("/" + n.replace("__", "/").replace("_", "."), s)
    return fill


def folders(*names):
    def fill(im):
        for n in names:
            im.dir("/" + n)
    return fill


def seq(*fills):
    def fill(im):
        for f in fills:
            f(im)
    return fill


def named(*names, size=8):
    return lambda im: [im.w("/" + n, size) for n in names] and None


def link(name, target):
    return lambda im: im.link("/" + name, target)


def deep(*more):
    return lambda im: (im.w(DEEP + "/FILE.TXT", 8), [im.w("/" + m, 5) for m in more]) and None


def zpart(size):
    return lambda im: im.w("/big.txt", size)


MIXED = "Long Mixed-Case Name.txt"
Z = ["xorriso", "-no_rc", "-outdev", "stdio:$IMG", "-rockridge", "on", "-zisofs", "level=9:block_size=32k", "-map", "$SRC", "/", "-set_filter_r", "--zisofs", "/", "--", "-commit"]
BOOT = files(boot_bin=2048, readme_txt=8)
CD = [*XORRISO, "-R", "-b", "isolinux.bin", "-c", "boot.cat", *NOEMU]
# (base case, number of its route) -> (writer, what fills the tree)
BASES = {
    ("ISO9660-VAL-DIR-001", 0): (PLAIN, folders("EMPTY")),
    ("ISO9660-VAL-DIR-002", 0): (PLAIN, lambda im: im.ops("numbered", "/", "00", "59", "F{n}.DAT")),
    ("ISO9660-VAL-DIR-006", 0): (PLAIN, files(D1__D2__D3__D4__D5__D6__D7__D8__D9__F_TXT=8)),
    ("ISO9660-VAL-ELTORITO-001", 0): ([*XORRISO, "-R", "-b", "boot.bin", "-c", "boot.cat", *NOEMU], BOOT),
    ("ISO9660-VAL-ELTORITO-013", 0): ([*CD, "-eltorito-alt-boot", "-e", "efi.img", "-no-emul-boot"], files(isolinux_bin=2048, efi_img=4096, readme_txt=8)),
    ("ISO9660-VAL-FILE-005", 0): ([*PLAIN, "--sort-weight", "1", "/A.DAT", "--sort-weight", "2", "/B.DAT", "--sort-weight", "3", "/C.DAT"], files(A_DAT=2048, B_DAT=2048, C_DAT=2048)),
    ("ISO9660-VAL-PATHTABLE-001", 1): (MKISOFS, seq(named("ABC/x.txt"), folders("ABC/FGH", "DE"))),
    ("ISO9660-VAL-RRATTR-001", 0): (RR, seq(named("a.txt"), lambda im: (im.do("chmod", "0640", "@/a.txt"), im.do("chown", "1000:100", "@/a.txt")))),
    ("ISO9660-VAL-RRATTR-010", 0): (["xorriso", "-no_rc", "-compliance", "rec_mtime_off", "-outdev", "stdio:$IMG", "-rockridge", "on", "-map", "$SRC", "/", "-commit"],
                        seq(named("a.txt"), lambda im: im.time("/a.txt", 978350400, 1012651200))),
    ("ISO9660-VAL-SYMLINK-001", 0): ([*RR, "-R"], seq(named("dir1/dir2/file.txt"), link("link", "dir1/dir2/file.txt"))),
    ("ISO9660-VAL-RRNAME-001", 0): (RR, named(MIXED)),
    ("ISO9660-VAL-RRNAME-003", 0): (RR, named("x" * 200)),
    ("ISO9660-VAL-RELOC-001", 0): ([*RR, "-R", "-rr_reloc_dir", "rr_moved"], deep()),
    ("ISO9660-VAL-VD-011", 0): (PLAIN, files(HELLO_TXT=6, SUB__A_TXT=2)),
    ("ISO9660-VAL-VD-011", 1): (MKISOFS, files(HELLO_TXT=6, SUB__A_TXT=2)),
    ("ISO9660-VAL-ZISOFS-001", 0): (Z, zpart(100000)),
}
# broken case, or its area -> (writer, what fills the tree), for an edit of a fresh image
FRESH = {
    "DIR": (PLAIN, two),
    "ISO9660-CHK-VD-033": ([*MKISOFS, "-J"], lambda im: (im.w("/lower_case_long_name.txt", 8), im.w("/sub/inner.txt", 8))),
    "ISO9660-DMG-DIR-023": (PLAIN, files(A_BIN=4096, B_BIN=6144, SUB__C_TXT=2)),
    "ISO9660-GRD-DIR-020": (PLAIN, files(SUB__A_TXT=100)),
    "ISO9660-GRD-INTERLEAVE-005": ([*PLAIN, "--sort-weight", "1", "/B.DAT", "--sort-weight", "2", "/A.DAT"], files(A_DAT=6144, B_DAT=2048)),
    "ISO9660-GRD-ZISOFS-012": (Z, lambda im: im.w("/small.txt", 10000)),
    "ISO9660-GRD-ZISOFS-014": (Z, seq(zpart(131072), lambda im: im.w("/next.txt", 32768))),
}


@functools.lru_cache
def load():
    return {r["id"]: r for r in map(json.loads, (CATALOG / "cases.jsonl").read_text(encoding="utf-8").splitlines())}


def broken(r):
    """Whether the case has an image of its own, made by edits that break a rule. The valid ones made so are in cases_clear.py."""
    return r["class"] != "VAL" and (any("-INV-" in o for o in r["old"]) if r.get("old") else True)


def rule(r):
    """The rule that a broken case's disc breaks, in words."""
    m = re.search(r"The rule it breaks: (.*?)\s*(?:Mistakes?: |$)", r.get("notes") or "", re.S)
    return re.sub(r"\s+", " ", m[1] if m else r.get("scenario") or r["id"])


def routes(r):
    b = r.get("build") or r.get("break")
    return b if isinstance(b, list) else [b]


def base_of(cid, route):
    """(writer, fill) of the base of a broken case's route."""
    if route["base"] == "fresh image":
        return FRESH.get(cid) or FRESH[cid.split("-")[2]]
    second = re.search(r"route 2 of the case|mkisofs route of the base case|the base's mkisofs route", route["how"])
    return BASES[route["base"], int(bool(second))]


def edits(route):
    """The edits of a route as the words of one editor command."""
    out = []
    for e in route["edits"]:
        out += ["put", e["structure"], str(e["offset"]), str(e["size"]), e["value"], "+"]
    return out + ["sum"] if route.get("checksum") == "recompute" else out[:-1]
