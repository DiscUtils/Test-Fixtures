#!/usr/bin/env python3
"""List every dosfstools test (tests/Makefile.am TESTS) as a TSV: one row per test.

Run:   python -I fsck_tests.py [--src-root DIR] [--at-tag dosfstools=v4.2]
                               --out .corpus-work/fat/lists/invariant/fsck-tests.tsv
Needs: Python 3; git only when <root>/dosfstools/<tag> is not a directory (then any
       checkout under <root>/dosfstools/* with the tag). --src-root defaults to
       $CORPUS_SRC, else ~/.cache/corpus-src. Works from the skill folder too.

REQUIRED_FROM: tests/Makefile.am is required from dosfstools v4.1 (the first release with
tests/); before it the list gets one "not present at <tag>" row.

Columns: item (test name as in TESTS, with extension), group (check|mkfs|label), value (the
damage / what it holds, from the hex images: the image type from the BPB, and for check-*
the regions where the .fsck image differs from the fixed reference .xxd, by area and
offset:length), key, ref (dosfstools:tests/<file>:<line in Makefile.am>), how (text+xxd),
notes (run recipe from tests/test-fsck|test-mkfs|test-label, expected exit codes, the
.args / .mkfs / .label content). The .fsck files are hex images, not expected message texts,
so no message text is listed: the expectation is exit code 1 on `fsck.fat -a`, then 0 on `-n`,
then the image equal to the .xxd reference.
Self-check: rows vs the number of *.fsck/*.mkfs/*.label files in tests/, and vs the TESTS
entries counted a second way (backslash-continued words ending in a test extension).
"""
import argparse, os, re, subprocess, sys

REQUIRED_FROM = {"dosfstools": "v4.1"}
HEADER = "item\tgroup\tvalue\tkey\tref\thow\tnotes\n"
EXT_GROUP = {".fsck": "check", ".mkfs": "mkfs", ".label": "label"}


def die(msg):
    print("error: " + msg, file=sys.stderr)
    sys.exit(2)


def vkey(t):
    return tuple(int(x) for x in re.findall(r"\d+", t))


class Src:
    def __init__(self, root, tag):
        self.tag = tag
        d = os.path.join(root, "dosfstools", tag)
        self.dir = d if os.path.isdir(d) else None
        self.git = None
        if not self.dir:
            base = os.path.join(root, "dosfstools")
            if os.path.isdir(base):
                for n in sorted(os.listdir(base)):
                    if os.path.exists(os.path.join(base, n, ".git")):
                        self.git = os.path.join(base, n)
                        break
            if not self.git:
                die("no tree at %s and no git checkout under %s" % (d, base))

    def _git(self, *a):
        r = subprocess.run(["git", "-C", self.git] + list(a), capture_output=True, timeout=60)
        if r.returncode != 0:
            die("git %s failed: %s" % (" ".join(a), r.stderr.decode("utf-8", "replace").strip()))
        return r.stdout

    def tests_files(self):
        """sorted file names directly under tests/ (empty list if the directory is absent)."""
        if self.dir:
            t = os.path.join(self.dir, "tests")
            return sorted(os.listdir(t)) if os.path.isdir(t) else []
        raw = self._git("ls-tree", "--name-only", "-z", self.tag, "tests/").decode("utf-8", "replace")
        return sorted(x.split("/", 1)[1] for x in raw.split("\0") if x)

    def read(self, name):
        if self.dir:
            with open(os.path.join(self.dir, "tests", name), "rb") as f:
                return f.read()
        return self._git("show", "%s:tests/%s" % (self.tag, name))


def unxxd(data):
    """xxd -r: bytes of an xxd hex dump; gaps and '*' lines are zero-filled."""
    buf = bytearray()
    for line in data.decode("ascii", "replace").splitlines():
        m = re.match(r"^([0-9a-fA-F]+): (.*)$", line)
        if not m:
            continue
        off = int(m.group(1), 16)
        hx = re.sub(r"\s", "", m.group(2).split("  ")[0])
        b = bytes.fromhex(hx[: len(hx) // 2 * 2])
        if len(buf) < off:
            buf.extend(b"\0" * (off - len(buf)))
        buf[off:off + len(b)] = b
    return bytes(buf)


def u16(b, o):
    return int.from_bytes(b[o:o + 2], "little") if len(b) >= o + 2 else 0


def u32(b, o):
    return int.from_bytes(b[o:o + 4], "little") if len(b) >= o + 4 else 0


class Geo:
    def __init__(self, img):
        self.ok = len(img) >= 512 and img[510:512] == b"\x55\xaa" and u16(img, 11) in (512, 1024, 2048, 4096)
        if not self.ok:
            self.ok = len(img) >= 512 and u16(img, 11) in (512, 1024, 2048, 4096)
        self.img = img
        if not self.ok:
            self.type = "?"
            return
        self.bps = u16(img, 11)
        self.spc = img[13] or 1
        self.res = u16(img, 14)
        self.nfats = img[16]
        self.rootent = u16(img, 17)
        self.fatsz = u16(img, 22) or u32(img, 36)
        tot = u16(img, 19) or u32(img, 32)
        self.rootsec = (self.rootent * 32 + self.bps - 1) // self.bps
        self.fat_start = self.res
        self.root_start = self.res + self.nfats * self.fatsz
        self.data_start = self.root_start + self.rootsec
        clusters = (tot - self.data_start) // self.spc
        self.type = "FAT32" if u16(img, 22) == 0 else ("FAT12" if clusters < 4085 else "FAT16")
        self.fsinfo = u16(img, 48) if self.type == "FAT32" else 0
        self.backup = u16(img, 50) if self.type == "FAT32" else 0
        self.rootclus = u32(img, 44) if self.type == "FAT32" else 0

    def area(self, off):
        if not self.ok:
            return "image"
        s = off // self.bps
        if s < self.res:
            if s == 0:
                return "boot"
            if self.type == "FAT32" and s == self.fsinfo:
                return "fsinfo"
            if self.type == "FAT32" and s == self.backup:
                return "boot-backup"
            return "reserved"
        if s < self.root_start:
            return "FAT%d" % (((s - self.fat_start) // self.fatsz) + 1) if self.fatsz else "FAT"
        if s < self.data_start:
            return "root"
        return "data"

    def label_boot(self):
        o = 71 if self.type == "FAT32" else 43
        return self.img[o:o + 11].decode("latin-1").rstrip(" ")

    def label_root(self):
        if self.type == "FAT32":
            sec = self.data_start + (self.rootclus - 2) * self.spc
            n = self.spc * self.bps
        else:
            sec, n = self.root_start, self.rootent * 32
        base = sec * self.bps
        for o in range(base, min(base + n, len(self.img)), 32):
            e = self.img[o:o + 32]
            if len(e) < 32 or e[0] == 0:
                break
            if e[0] != 0xE5 and e[11] & 0x0F != 0x0F and e[11] & 0x08:
                return e[:11].decode("latin-1").rstrip(" ")
        return None


def diff_regions(a, b, gap=8):
    n = max(len(a), len(b))
    regs, start, last = [], None, None
    CH = 4096
    for base in range(0, n, CH):
        if a[base:base + CH] == b[base:base + CH]:
            continue
        for i in range(base, min(base + CH, n)):
            x = a[i] if i < len(a) else -1
            y = b[i] if i < len(b) else -1
            if x != y:
                if start is None:
                    start = i
                elif i - last > gap:
                    regs.append((start, last - start + 1))
                    start = i
                last = i
    if start is not None:
        regs.append((start, last - start + 1))
    return regs

# short hand descriptions of the damage each check-* test is named for (the diff below is
# computed; these say what the name means)
CHECK_DESC = {
    "check-bad_names": "directory entry with illegal name characters",
    "check-fat12_first_cluster": "FAT12 entry 0/1 media or reserved values wrong (run with -F 1)",
    "check-fat16_first_cluster": "FAT16 entry 0/1 media or reserved values wrong (run with -F 1)",
    "check-fat32_first_cluster": "FAT32 entry 0/1 media or reserved values wrong (run with -F 1)",
    "check-fat16_dos_cln_shut": "FAT16 clean-shutdown flag in FAT entry 1 clear",
    "check-fat32_dos_cln_shut": "FAT32 clean-shutdown flag in FAT entry 1 clear",
    "check-chain_to_free_cluster": "cluster chain runs into a free cluster",
    "check-chain_too_long": "cluster chain longer than file size",
    "check-chain_to_other_file": "cluster chain shared with another file",
    "check-circular_chain": "circular cluster chain",
    "check-duplicate_names": "two entries with the same name",
    "check-dot_entries": "directory '.'/'..' entries wrong",
    "check-huge": "huge FAT32 image (XFAIL, no reference .xxd)",
    "check-label-different": "boot-sector label differs from root-directory label",
    "check-label-only-boot": "label only in boot sector, none in root directory",
    "check-label-only-root": "label only in root directory, none in boot sector",
}


def fmt_regions(g, regs, cap=4):
    parts = ["%s@0x%x+%d" % (g.area(o), o, n) for o, n in regs[:cap]]
    if len(regs) > cap:
        parts.append("+%d more" % (len(regs) - cap))
    return ", ".join(parts)


def esc(s):
    return s.replace("\\", "\\\\").replace("\t", "\\t").replace("\r", "").replace("\n", "\\n")


def parse_makefile(text):
    """(list of (test, line)), second count of test-extension words in the TESTS block."""
    lines = text.splitlines()
    tests, i = [], None
    for n, l in enumerate(lines, 1):
        if l.startswith("TESTS ="):
            i = n
            break
    if i is None:
        die("no TESTS = in tests/Makefile.am")
    n = i
    while n <= len(lines):
        l = lines[n - 1]
        for w in re.findall(r"[A-Za-z0-9_.\-]+\.(?:fsck|mkfs|label)\b", l):
            tests.append((w, n))
        if not l.rstrip().endswith("\\"):
            break
        n += 1
    block = "\n".join(lines[i - 1:n])
    second = len(re.findall(r"\S+\.(?:fsck|mkfs|label)(?=\s|\\|$)", block))
    xfail = []
    for l in lines:
        if l.startswith("XFAIL_TESTS"):
            xfail = re.findall(r"\S+\.(?:fsck|mkfs|label)", l)
    return tests, second, xfail


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src-root", default=os.environ.get("CORPUS_SRC") or os.path.join(os.path.expanduser("~"), ".cache", "corpus-src"))
    ap.add_argument("--dosfstools-tag", default="v4.2")
    ap.add_argument("--out", default=".corpus-work/fat/lists/invariant/fsck-tests.tsv")
    ap.add_argument("--at-tag", action="append", default=[], metavar="NAME=TAG")
    a = ap.parse_args()
    for spec in a.at_tag:
        name, _, tag = spec.partition("=")
        if name == "dosfstools" and tag:
            a.dosfstools_tag = tag
        else:
            die("--at-tag wants dosfstools=TAG, got %r" % spec)
    tag = a.dosfstools_tag
    src = Src(a.src_root, tag)
    files = src.tests_files()
    rows = []
    if "Makefile.am" not in files:
        if vkey(tag) >= vkey(REQUIRED_FROM["dosfstools"]):
            die("tests/Makefile.am missing at %s (required from %s)" % (tag, REQUIRED_FROM["dosfstools"]))
        rows.append(("tests", "other", "not present at " + tag, "dosfstools:tests/Makefile.am:0", "text-only",
                     "tests/ first appears in %s" % REQUIRED_FROM["dosfstools"]))
        counts = "rows=1 (not present at %s)" % tag
    else:
        tests, second, xfail = parse_makefile(src.read("Makefile.am").decode("utf-8", "replace"))
        if not tests:
            die("no tests found in Makefile.am")
        fset = set(files)
        for t, ln in tests:
            if t not in fset:
                die("TESTS names %s but tests/ has no such file" % t)
            base, ext = os.path.splitext(t)
            grp = EXT_GROUP[ext]
            ref = "dosfstools:tests/%s:%d" % (t, ln)
            extra = lambda e: src.read(base + e).decode("utf-8", "replace").strip() if base + e in fset else None
            xf = "; listed in XFAIL_TESTS (expected to fail)" if t in xfail else ""
            if ext == ".fsck":
                dmg = unxxd(src.read(t))
                g = Geo(dmg)
                args = extra(".args")
                if base + ".xxd" in fset:
                    ok = unxxd(src.read(base + ".xxd"))
                    regs = diff_regions(dmg, ok)
                    d = "%s %dK; differs from fixed image at %s" % (g.type, len(dmg) // 1024, fmt_regions(g, regs)) if regs else "%s; no byte differs" % g.type
                    cmpnote = "fixed image must equal %s.xxd" % base
                else:
                    d = "%s %dK (no .xxd reference)" % (g.type, len(dmg) // 1024)
                    cmpnote = "no .xxd reference"
                val = (CHECK_DESC.get(base) or "damage not described") + "; " + d
                notes = ("run: fsck.fat -a%s IMG, exit must be 1 (0 = error undetected, test exit 100); "
                         "then fsck.fat -n IMG, exit must be 0; %s; image built by xxd -r from %s%s"
                         % (" " + args if args else "", cmpnote, t, xf))
            elif ext == ".mkfs":
                sh = src.read(t).decode("utf-8", "replace")
                vars_ = dict(re.findall(r'^(ARGS|SIZE|CMP_LIMIT)=(.*)$', sh, re.M))
                ref_img = unxxd(src.read(base + ".xxd")) if base + ".xxd" in fset else b""
                g = Geo(ref_img)
                val = "mkfs.fat output %s (reference %d bytes)" % (g.type, len(ref_img))
                notes = ("run: mkfs.fat -C -v --invariant %s IMG %s; cmp %s with %s.xxd (exit 0); then fsck.fat -n IMG (exit 0); "
                         "ARGS=%s SIZE=%s CMP_LIMIT=%s%s"
                         % (vars_.get("ARGS", "").strip('"'), vars_.get("SIZE", ""), "--bytes=" + vars_["CMP_LIMIT"] if vars_.get("CMP_LIMIT") else "whole image", base,
                            vars_.get("ARGS", ""), vars_.get("SIZE", ""), vars_.get("CMP_LIMIT", ""), xf))
            else:
                lab = src.read(t).decode("latin-1").rstrip("\n")
                g = Geo(unxxd(src.read(base + ".xxd")))
                rl = g.label_root()
                val = "%s image; boot label %r, root-dir label %s; fatlabel prints %r" % (
                    g.type, g.label_boot(), repr(rl) if rl is not None else "none", lab)
                notes = ("run: fatlabel IMG; stdout must equal %s (diff exit 0); stderr must be empty only when CHECK_ERRORS=1; "
                         "image built by xxd -r from %s.xxd%s" % (t, base, xf))
            rows.append((base if False else t, grp, val, ref, "text+xxd", esc(notes)))
        # self-check, counted a second way
        nfiles = sum(1 for f in files if os.path.splitext(f)[1] in EXT_GROUP)
        if not (len(rows) == len(tests) == second == nfiles):
            die("self-check mismatch: rows=%d tests=%d makefile-words=%d files=%d" % (len(rows), len(tests), second, nfiles))
        counts = "rows=%d files=%d" % (len(rows), nfiles)
    seen, out = set(), []
    for r in rows:
        if any(c in x for x in r[:3] for c in "\t\n\r"):
            die("tab/newline in %r" % (r[:3],))
        k = "%s|%s|%s" % r[:3]
        if k in seen:
            die("duplicate key " + k)
        seen.add(k)
        out.append(r[:3] + (k,) + r[3:])
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    with open(a.out, "w", encoding="utf-8", newline="\n") as f:
        f.write(HEADER)
        for r in out:
            f.write("\t".join(r) + "\n")
    print("%s tag=%s self-check: ok" % (counts, tag), file=sys.stderr)


if __name__ == "__main__":
    main()
