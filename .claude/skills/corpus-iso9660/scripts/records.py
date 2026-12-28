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


def joliet(im):
    im.w("/A.TXT", 6)
    im.w("/DIR/B.TXT", 5)


def four_boot(im):
    im.w("/boot.bin", 2048)
    im.w("/a.img", 2048)
    im.w("/b.img", 4096)
    im.w("/c.img", 6144)
    im.w("/readme.txt", 8)


def hidden(im):
    im.w("/shown.txt", 700)
    im.w("/hidden.txt", 600)
    im.w("/hdir/inner.txt", 500)


def sparse(im):
    """RRIP 1.12 4.1.7: a header block, one index block, two pieces of 256 bytes: 1024 bytes of which the first and the last piece are there."""
    b32 = lambda n: struct.pack("<I", n) + struct.pack(">I", n)  # noqa: E731
    head = b"SF\x15\x01" + b32(0) + b32(1024) + b"\1"
    table = b"".join(b32(n) for n in (16, 1 << 31, 1 << 31, 17))
    im.ops("data", "/sparse.bin", 4608, f"0={head.hex()}", f"2048={table.hex()}", f"2080={b32(1 << 31).hex()}*252", "4096=41*256", "4352=42*256")
    im.ed("use", "/sparse.bin", *["PX", "TF"], "SF:" + head[4:].hex(), "NM")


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


def node(name, *words):
    return lambda im: im.do("mknod", "@/" + name, *words)


def zpart(size):
    return lambda im: im.w("/big.txt", size)


def later_session(im):
    im.w("/one/a.txt", 3000)
    im.w("/two/b.txt", 3000)


MIXED = "Long Mixed-Case Name.txt"
Z = ["xorriso", "-no_rc", "-outdev", "stdio:$IMG", "-rockridge", "on", "-zisofs", "level=9:block_size=32k", "-map", "$SRC", "/", "-set_filter_r", "--zisofs", "/", "--", "-commit"]
BOOT = files(boot_bin=2048, readme_txt=8)
CD = [*XORRISO, "-R", "-b", "isolinux.bin", "-c", "boot.cat", *NOEMU]
# (base case, number of its route) -> (writer, what fills the tree)
BASES = {
    ("DIR-001", 0): (PLAIN, folders("EMPTY")),
    ("DIR-002", 0): (PLAIN, lambda im: im.ops("numbered", "/", "00", "59", "F{n}.DAT")),
    ("DIR-006", 0): (PLAIN, files(D1__D2__D3__D4__D5__D6__D7__D8__D9__F_TXT=8)),
    ("ELTORITO-001", 0): ([*XORRISO, "-R", "-b", "boot.bin", "-c", "boot.cat", *NOEMU], BOOT),
    ("ELTORITO-001", 1): ([*MKISOFS, "-R", "-b", "boot.bin", "-c", "boot.cat", *NOEMU], BOOT),
    ("ELTORITO-008", 0): ([*XORRISO, "-R", "-b", "floppy.img", "-c", "boot.cat"], files(floppy_img=1474560, readme_txt=8)),
    ("ELTORITO-009", 0): ([*XORRISO, "-R", "-b", "hd.img", "-c", "boot.cat", "-hard-disk-boot", "-boot-load-size", "1"],
                          seq(lambda im: im.ops("disk", "/hd.img", 1032192, 131, 63, 1953), files(readme_txt=8))),
    ("ELTORITO-013", 0): ([*CD, "-eltorito-alt-boot", "-e", "efi.img", "-no-emul-boot"], files(isolinux_bin=2048, efi_img=4096, readme_txt=8)),
    ("ELTORITO-014", 0): ([*XORRISO, "-R", "-b", "a.bin", "-c", "boot.cat", *NOEMU, "-eltorito-alt-boot", "-e", "b.bin", "-no-emul-boot", "-eltorito-alt-boot", "-eltorito-platform", "PPC",
                           "-b", "c.bin", "-no-emul-boot"], files(a_bin=2048, b_bin=2048, c_bin=2048, readme_txt=8)),
    ("ENHANCED-001", 0): ([*PLAIN, "-iso-level", "4"], named("a_very_long_file_name_that_is_well_over_thirty_one_characters.data", "two..dots.lower.case.txt", "report;1", "trailing.", "Mixed.Dir/inner.txt")),
    ("FILE-005", 0): ([*PLAIN, "--sort-weight", "1", "/A.DAT", "--sort-weight", "2", "/B.DAT", "--sort-weight", "3", "/C.DAT"], files(A_DAT=2048, B_DAT=2048, C_DAT=2048)),
    ("FILE-008", 0): ([*PLAIN, "-iso-level", "3"], lambda im: im.w("/BIG.DAT", ranges="0:4096,4294963200:4096")),
    ("FLAGS-001", 0): ([*MKISOFS, "-hidden", "hidden.txt", "-hidden", "hdir"], hidden),
    ("FLAGS-002", 0): (PLAIN, files(aaa_txt=10, aab_txt=13)),
    ("JNAME-005", 0): ([*PLAIN, "-J", "-joliet-utf16", "-input-charset", "utf-8"], named("smile-\U0001f600.txt", "\U0002000b.txt")),
    ("JOLIET-001", 0): ([*PLAIN, "-J"], named("Read Me - Long Mixed Case Name.Text", "Sub Directory/another_File.bin")),
    ("JOLIET-001", 1): ([*MKISOFS, "-J"], named("lower_case_long_name.txt", "sub/inner.txt")),
    ("NAME-001", 0): ([*PLAIN, "-iso-level", "1"], named("name.ext")),
    ("NAME-001", 1): (MKISOFS, named("name.ext")),
    ("PATHTABLE-001", 0): (PLAIN, seq(named("ABC/x.txt"), folders("ABC/FGH", "DE"))),
    ("PATHTABLE-001", 1): (MKISOFS, seq(named("ABC/x.txt"), folders("ABC/FGH", "DE"))),
    ("PATHTABLE-004", 0): (MKISOFS, folders("SUB")),
    ("RRATTR-001", 0): (RR, seq(named("a.txt"), lambda im: (im.do("chmod", "0640", "@/a.txt"), im.do("chown", "1000:100", "@/a.txt")))),
    ("RRATTR-003", 0): (RR, seq(folders("dir1"), lambda im: (im.do("chmod", "0750", "@/dir1"), im.do("chown", "1000:0", "@/dir1")))),
    ("RRATTR-006", 0): ([*XORRISO, "-hardlinks"], seq(named("a.txt"), lambda im: im.do("ln", "@/a.txt", "@/b.txt"))),
    ("RRATTR-008", 0): ([*MKISOFS, "-R"], seq(node("null", "c", "1", "3"), node("sda", "b", "8", "1"))),
    ("RRATTR-010", 0): (["xorriso", "-no_rc", "-compliance", "rec_mtime_off", "-outdev", "stdio:$IMG", "-rockridge", "on", "-map", "$SRC", "/", "-commit"],
                        seq(named("a.txt"), lambda im: im.time("/a.txt", 978350400, 1012651200))),
    ("RRATTR-013", 0): (["xorriso", "-no_rc", "-outdev", "stdio:$IMG", "-rockridge", "on", "-map", "$SRC", "/", "-alter_date", "m", "2200.06.15.120000", "/a.txt", "--",
                         "-alter_date", "m", "1850.06.15.120000", "/b.txt", "--", "-commit"], named("a.txt", "b.txt")),
    ("RRATTR-015", 0): (RR, sparse),
    ("RRLINK-001", 0): ([*RR, "-R"], seq(named("dir1/dir2/file.txt"), link("link", "dir1/dir2/file.txt"))),
    ("RRLINK-003", 0): ([*RR, "-R"], seq(link("l_mix", "../a/./b"), link("l_mix2", "c/./d"), link("l_dot", "."), link("l_up", ".."))),
    ("RRLINK-006", 0): ([*RR, "-R"], link("link", "/".join(c * 100 for c in "abc"))),
    ("RRNAME-001", 0): (RR, named(MIXED)),
    ("RRNAME-003", 0): (RR, named("x" * 200)),
    ("RRRELOC-001", 0): ([*RR, "-R", "-rr_reloc_dir", "rr_moved"], deep()),
    ("RRRELOC-004", 0): ([*RR, "-R", "-rr_reloc_dir", "rr_moved"], deep("rr_moved/KEEP.TXT")),
    ("SUSP-008", 1): ([*MKISOFS, "-R"], lambda im: im.w("/D/" + "n" * 200, 0)),
    ("TIME-006", 0): (PLAIN, named("FILE.TXT")),
    ("TREE-001", 0): ([*XORRISO, "-J", "-iso-level", "4"], seq(named("Mixed Name.txt", "a" * 80 + ".txt", "sub/inner.txt"), link("link", "Mixed Name.txt"))),
    ("VD-001", 0): (PLAIN, files(HELLO_TXT=6, SUB__A_TXT=2)),
    ("VD-001", 1): (MKISOFS, files(HELLO_TXT=6, SUB__A_TXT=2)),
    ("ZISOFS-001", 0): (Z, zpart(100000)),
}
FRESH = {
    "DIR": (PLAIN, two), "DIR-013": (MKISOFS, files(HELLO_TXT=6)), "JNAME": ([*PLAIN, "-J"], joliet),
    "ELTORITO-006": ([*XORRISO, "-R", "-b", "boot.bin", "-c", "boot.cat", *NOEMU, *(x for n in "abc" for x in ("-eltorito-alt-boot", "-e", f"{n}.img", "-no-emul-boot"))], four_boot),
    "NAME-003.3": (PLAIN, files(DD__F_TXT=8)), "NAME-003.4": (PLAIN, files(D__F_TXT=8)),
    "INTERLEAVE-001": ([*PLAIN, "--sort-weight", "1", "/B.DAT", "--sort-weight", "2", "/A.DAT"], files(A_DAT=6144, B_DAT=2048)),
    "PATHTABLE-006": (MKISOFS, folders("AAA", "BBB")),
    "RRATTR-004": (RR, seq(named("a.txt"), lambda im: (im.w("/Zebra Last.txt", 4), im.do("chmod", "0640", "@/Zebra Last.txt")))),
    "RRATTR-008": (["xorriso", "-no_rc", "-compliance", "new_rr", "-outdev", "stdio:$IMG", "-map", "$SRC", "/", "-commit"], files(a_txt=5, b_txt=9)),
    "RRRELOC-001": ([*RR, "-R", "-rr_reloc_dir", "rr_moved"], lambda im: [im.w(f"/{r}/d2/d3/d4/d5/d6/d7/same/e1/e2/e3/e4/e5/e6/FILE.TXT", 8) for r in "ab"] and None),
    "DIR-009": (PLAIN, files(SUB__A_TXT=100)),
    "SUSP-003": (RR, lambda im: named("Long Mixed-Case Name.txt", "zz second name.txt")(im)),
    "ZISOFS-003.3": (Z, seq(zpart(131072), lambda im: im.w("/next.txt", 32768))),
    "ZISOFS-001": ([x.replace("$SRC", "$SRC") for x in Z], lambda im: im.w("/small.txt", 10000)),
}
# what comes before the break's own edits, where its base is an edited form itself: the record says it in words
BEFORE = {
    "DIR-012": ["put", "directory record of path /AAA.TXT in the plain tree", "25", "1", "04", "+", "put", "directory record identifier of path /AAB.TXT in the plain tree", "2", "1", "41", "then"],
    "DIR-013": ["blocks", "1024", "then"],
    "ELTORITO-006": ["put", "boot catalog entry 2", "2", "2", "le16 2", "+", "put", "boot catalog entry 3", "1", "1", "20", "+", "put", "boot catalog entry 3", "12", "1", "01", "+",
                     "put", "boot catalog entry 4", "0", "32", "4400" + "41" * 30, "then"]}
# the edits of a break in other words, where the record's bytes hold block numbers that a writer chooses by the order in which it finds the names
OWN = {"PATHTABLE-006": ["tables", "1,3,2"]}


@functools.lru_cache
def load():
    out = {}
    for name in ("cases", "invariants"):
        for line in (CATALOG / f"{name}.jsonl").read_text(encoding="utf-8").splitlines():
            r = json.loads(line)
            out[r["id"]] = r
    return out


def routes(r):
    b = r.get("build") or r.get("break")
    return b if isinstance(b, list) else [b]


def base_of(rule, k, route):
    """(writer, fill) of the base of a break: rule without prefix, the number of its route."""
    if route["base"] == "fresh image":
        return next(FRESH[x] for x in (f"{rule}.{k}", rule, rule.split("-")[0]) if x in FRESH)
    second = re.search(r"route 2 of the case|mkisofs route of the base case|the base's mkisofs route", route["how"]) or rule in ("NAME-003", "TREE-001", "SUSP-013")
    key = (route["base"].replace("ISO9660-", ""), int(bool(second)))
    return BASES[key]


def edits(rule, k, route):
    """The edits of a route as the words of one editor command."""
    if rule in OWN:
        return OWN[rule]
    out = list(BEFORE.get(rule, []))
    for e in route["edits"]:
        out += ["put", e["structure"], str(e["offset"]), str(e["size"]), e["value"], "+"]
    return out + ["sum"] if route.get("checksum") == "recompute" else out[:-1]
