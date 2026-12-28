#!/usr/bin/env python3
"""Run the build routes of the live cases of areas file, zisofs and eltorito and check the bytes each record claims.

    python3 run-areas-b.py REPO [--out /root/iso9660-areas-b] [--only ISO9660-ZISOFS-001,...]

WSL Ubuntu as root (pinned xorriso and mkisofs; genisoimage, makefs, libarchive 3.8.12 bsdtar). Writes OUT/results.tsv.
Images stay in OUT/work/<case>.<route>.iso (holes are dug; an image above 1 GiB of allocated blocks is deleted).
Self-check: every live route of the three areas must get a row (counted a second way from the records), else exit 1.
"""
import argparse, json, mmap, os, re, shutil, struct, subprocess, sys, zlib, collections

ap = argparse.ArgumentParser()
ap.add_argument("repo")
ap.add_argument("--out", default="/root/iso9660-areas-b")
ap.add_argument("--only", default="")
A = ap.parse_args()
sys.path.insert(0, A.repo + "/.claude/skills/corpus-iso9660/scripts")
import isoparse  # noqa: E402
from isoparse import le32  # noqa: E402

TOOLS = {"xorriso": "/opt/corpus/tools/xorriso-1.5.8.pl02/bin/xorriso",
         "mkisofs": "/opt/corpus/src/schilytools-2024-03-21/mkisofs/OBJ/x86_64-linux-gcc/mkisofs",
         "genisoimage": "/usr/bin/genisoimage", "makefs": "/usr/sbin/makefs", "bsdtar": "/root/libarchive-3.8.12/bsdtar"}
for t in TOOLS.values():
    if not os.path.exists(t):
        sys.exit("missing " + t)


class Iso(isoparse.Iso):
    def __init__(self, path):
        with open(path, "rb") as h:
            self.b = mmap.mmap(h.fileno(), 0, access=mmap.ACCESS_COPY)
        self.vds, n = [], 16
        while self.b[n * 2048 + 1:n * 2048 + 6] == b"CD001":
            self.vds.append(n)
            if self.b[n * 2048] == 255:
                break
            n += 1
        self.pvd = next(n for n in self.vds if self.b[n * 2048] == 1) * 2048
        self.bs = struct.unpack_from("<H", self.b, self.pvd + 128)[0]
        self.skip = 0
        self.recs = self.walk(self.pvd)

    def cat(self):
        return le32(self.b, 17 * 2048 + 0x47) * 2048

    def place(self, s):
        if s == "boot record descriptor":
            return 17 * 2048
        if s == "boot catalog default entry":
            return self.cat() + 32
        m = re.match(r"boot catalog entry (\d+)$", s)
        if m:
            return self.cat() + 32 * int(m.group(1))
        if s == "first supplementary descriptor":
            return self.vd(2)
        return isoparse.Iso.place(self, s)


def apply(src, dst, edits, notes):
    iso = Iso(src)
    out = bytearray(iso.b[:])
    for e in edits:
        if e["value"] == "00 fill":
            v = bytes(e["size"])
        else:
            v = isoparse.value(e["value"], e["size"])
        if len(v) != e["size"]:
            raise ValueError(f"{len(v)} bytes for size {e['size']} in {e['field']} at {e['structure']}")
        o = iso.place(e["structure"]) + e["offset"]
        notes.append(o)
        out[o:o + len(v)] = v
    open(dst, "wb").write(out)


# ---- input trees ------------------------------------------------------------------------------------------------------------
def T(n):
    return b"".join(b"line %08d\n" % i for i in range(20000))[:n]


def pat(n, mod=251, add=0):
    one = bytes((i + add) % mod for i in range(mod))
    return (one * (n // mod + 1))[:n]


def w(p, data=b"", size=None, marks=()):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "wb") as h:
        h.write(data)
        for off, m in marks:
            h.seek(off)
            h.write(m)
        if size is not None:
            h.truncate(size)


def fill(*parts):
    return b"".join(c.encode() * n for c, n in parts)


def R(n, au, c=None, m=None):
    r = bytearray(n * 2048)
    r[8:10] = b"\xaa\xaa"
    for o in (10, 27, 44, 61):
        r[o:o + 17] = b"0" * 16 + b"\0"
    if c:
        r[10:27] = c.encode() + b"\0"
    if m:
        r[27:44] = m.encode() + b"\0"
    r[180] = 1
    r[246:250] = struct.pack("<H", au) + struct.pack(">H", au)
    r[250:250 + au] = b"U" * au
    return bytes(r)


BIG = 4294967296
MARKS4 = ((0, b"HEAD"), (4294965248, b"SEC2"), (BIG - 4, b"END\n"))
README = {"readme.txt": b"content\n"}
ABC = {"a.bin": pat(2048), "b.bin": pat(2048, 241), "c.bin": pat(2048, 239), **README}


def files(d):
    def go(cd):
        for n, v in d.items():
            w(cd + "/tree/" + n, v)
    return go


def big(name, size, marks, mode=None, mtime=None, extra=()):
    def go(cd):
        w(cd + "/tree/" + name, size=size, marks=marks)
        for n in extra:
            w(cd + "/tree/" + n)
        if mode:
            os.chmod(cd + "/tree/" + name, mode)
        if mtime:
            os.utime(cd + "/tree/" + name, (mtime, mtime))
    return go


def links(cd):
    w(cd + "/tree/A.DAT", b"A" * 3000)
    os.link(cd + "/tree/A.DAT", cd + "/tree/B.DAT")
    os.makedirs(cd + "/tree/D")
    os.link(cd + "/tree/A.DAT", cd + "/tree/D/C.DAT")


def sparse_files(entries):
    """name -> (size, written head bytes)"""
    def go(cd):
        for n, (size, head) in entries.items():
            w(cd + "/tree/" + n, head, size=size)
    return go


ABCF = {"A.DAT": b"A" * 2048, "B.DAT": b"B" * 2048, "C.DAT": b"C" * 2048}


def inter(n, blocks):
    return b"".join(c.encode() * 2048 for c in blocks)


# (case, route index) -> input tree; variants handled by the variant name
def tree_of(cid, k, var):
    by_case = {
        "ISO9660-FILE-001": files({"A.DAT": fill(("A", 3000), ("Z", 1096))}),
        "ISO9660-FILE-002": files({"E.DAT": b"", "A.DAT": b"A" * 2048}),
        "ISO9660-FILE-003": files({"A1.DAT": b"", "A2.DAT": b"", "B.DAT": b"B" * 3000}),
        "ISO9660-FILE-004": links if k != 2 else files({"A.DAT": b"A" * 3000, "B.DAT": b"A" * 3000, "D/C.DAT": b"A" * 3000}),
        "ISO9660-FILE-005": files(ABCF) if k == 0 else files({"C.DAT": b"content\n"}),
        "ISO9660-FILE-006": big("BIG.DAT", 1 << 31, (((1 << 31) - 4, b"END\n"),)),
        "ISO9660-FILE-007": big("BIG.DAT", BIG - 1 - k, ((BIG - 5 - k, b"END\n"),)),
        "ISO9660-FILE-008": big("BIG.DAT", BIG, MARKS4) if k < 2 else files({"A.DAT": b"A" * 2048, "B.DAT": b"B" * 4096, "C.DAT": b"C" * 1000}),
        "ISO9660-FILE-009": files({"A.DAT": fill(("A", 3000), ("Z", 1096)), "B.DAT": b"B" * 5000}),
        "ISO9660-FILE-010": files(ABCF), "ISO9660-FILE-011": files(ABCF),
        "ISO9660-FILE-012": big("BIG.DAT", 8589930496, ((0, b"HEAD"), (4294965248, b"SEC2"), (8589930496 - 4, b"END\n"))) if k == 0 else
        files({f"{c}.DAT": c.encode() * (1000 if c in "CF" else 2048) for c in "ABCDEFGHI"}),
        "ISO9660-FILE-013": big("BIG.DAT", BIG, MARKS4, extra=[f"A{i:02}.DAT" for i in range(46)]) if k < 2 else
        files({**{f"A{i:02}.DAT": b"" for i in range(46)}, "BIG.DAT": b"B" * 2048, "BIH.DAT": b"C" * 1000}),
        "ISO9660-FILE-014": files({f"F{i:03}.DAT": bytes([i + 1]) * 2048 for i in range(102)}),
        "ISO9660-FILE-015": big("BigFileWithLongName.dat", BIG, MARKS4, mode=0o640, mtime=981173106),
        "ISO9660-INTERLEAVE-001": files({"A.DAT": inter(0, "apbqc"), "B.DAT": b"Z" * 2048, "C.DAT": inter(0, "dexfg")}),
        "ISO9660-INTERLEAVE-002": files({"A.DAT": fill(("a", 2048), ("b", 2048), ("c", 904))}),
        "ISO9660-INTERLEAVE-003": files({"A.DAT": R(1, 0) + inter(0, "paqb")}),
        "ISO9660-XAR-001": files({"A.DAT": R(1, 0) + b"A" * 2999 + b"E"}),
        "ISO9660-XAR-002": files({"A.DAT": R(2, 3000) + b"D" * 3000}),
        "ISO9660-XAR-003": files({"A.DAT": R(1, 0) + b"A" * 2048, "B.DAT": R(2, 2000) + b"B" * 4096, "C.DAT": R(3, 4000) + b"C" * 1000}),
        "ISO9660-XAR-004": files({"A.DAT": R(1, 0, "1999010203040500", "2001030405060700") + b"A" * 1000}),
    }
    if cid in by_case:
        return by_case[cid]
    if cid in ("ISO9660-ELTORITO-001", "ISO9660-ELTORITO-003"):
        return files({"boot.bin": pat(2048), **README})
    if cid == "ISO9660-ELTORITO-005":
        return files({"boot.bin": pat(4096), **README})
    if cid == "ISO9660-ELTORITO-006":
        if k == 2:
            return files({"boot.bin": pat(8192), **README})
        if var == "full":
            return lambda cd: (sparse_files({"boot.bin": (33555456, pat(8192))})(cd), files(README)(cd))
        return files({"boot.bin": pat(8192), **README})
    if cid == "ISO9660-ELTORITO-007":
        return (lambda cd: (files({"boot.bin": pat(2048), **README})(cd), sparse_files({"efi.img": (33554432, pat(2048, 241))})(cd)))
    if cid == "ISO9660-ELTORITO-008":
        if k in (2, 3):
            return files({"floppy.img": pat(1228800), "filler.dat": bytes(4194304)})
        return files({"floppy.img": pat(int(var or 1474560)), **README})
    if cid == "ISO9660-ELTORITO-020":
        return files({"boot.bin": pat(2048), **README})
    if cid == "ISO9660-ELTORITO-021":
        return files({"boot.bin": pat(4096), **README})
    if cid in ("ISO9660-ELTORITO-023", "ISO9660-ELTORITO-024"):
        return files({"boot.bin": pat(2048), **README})
    raise KeyError(cid)


# ---- commands ---------------------------------------------------------------------------------------------------------------
CMD = re.compile(r"(?:Command:|[Tt]hen:|Fresh image:) ((?:xorriso|mkisofs|genisoimage|bsdtar|makefs) .*?)(?=\.(?:\s|$)|; )", re.S)


def command_of(cid, route, var):
    how = route["how"]
    if cid == "ISO9660-FILE-012" and route["by"] == "writer":
        return "bsdtar --format iso9660 --options iso-level=3 -cf img -C tree ."  + " ."
    if cid == "ISO9660-ELTORITO-019":
        return how[how.index("opts='-o rockridge'"):how.index("out.iso tree") + len("out.iso tree")]
    if cid.startswith("ISO9660-ELTORITO-011") and var == "Mac":
        return CMD.findall(how)[0].replace("-eltorito-platform PPC", "-eltorito-platform Mac")
    found = CMD.findall(how)
    if not found:
        raise KeyError("no command in how")
    c = re.sub(r" \((?:second|the second) variant.*$", "", found[0])
    if cid == "ISO9660-ELTORITO-012":
        c = found[0] if var == "section header" else found[1]
    if cid == "ISO9660-ELTORITO-006" and var in ("1", "full"):
        c = c.replace("-boot-load-size 4", "-boot-load-size " + var)
    if cid == "ISO9660-ZISOFS-002" and var:
        c = c.replace("block_size=64k", var)
    if cid in ("ISO9660-ZISOFS-006", "ISO9660-ZISOFS-007") and var:
        c = c.replace("susp_z2=off", var)
    return c


def option_gaps(route, cmd):
    """Options of the route that the command in `how` does not hold."""
    toks = cmd.replace("'", "").replace(",", " ").split()
    out = []
    for o in route.get("options", []):
        if isinstance(o, str):
            parts = o.replace(",", " ").split()
        else:
            v = str(o.get("value", "on"))
            parts = [o["option"].split(":", 1)[1]] + ([] if v == "on" else v.split())
        for p in parts:
            if p.startswith("...") or p in ("-as mkisofs",):
                continue
            if not any(p == t or t.endswith("=" + p) or t.startswith(p + "=") for t in toks) and p not in cmd:
                out.append(p)
    return out


def run_shell(cd, script):
    env = dict(os.environ, TZ="UTC0", LC_ALL="C")
    with open(cd + "/.cmd.sh", "w") as h:
        h.write("umask 022\n" + script + "\n")
    p = subprocess.run(["bash", ".cmd.sh"], cwd=cd, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, timeout=3600)
    lines = [x for x in p.stdout.decode("latin1").splitlines() if x.strip()]
    bad = [x for x in lines if re.search(r"(?i)fail|sorry|fatal|error|unknown|unrecog|cannot|warning|not ", x)]
    return p.returncode, (bad or lines or [""])[-1 if not bad else 0][:250]


def pieces(cd, name, parts):
    w(cd + "/" + name, b"".join(c.encode() * n for c, n in parts))


def new_recipe(cid, var, cd):
    """Cases added after the first run, whose how commands name full paths: (command, image written)."""
    x, m = TOOLS["xorriso"], TOOLS["mkisofs"]
    if cid == "ISO9660-ELTORITO-026":
        w(cd + "/t/boot.img", pat(2048))
        w(cd + "/t/HELLO.TXT", b"hello\n")
        return f"{m} -quiet -b boot.img -c boot.cat -no-emul-boot -boot-load-size 4 -o base.iso t", "base.iso"
    if cid == "ISO9660-INTERLEAVE-004":
        for name, chars in (("A.DAT", "apbqc"), ("B.DAT", "Z"), ("C.DAT", "dexfg")):
            pieces(cd, "tree/" + name, [(c, 2048) for c in chars])
        return f"{x} -no_rc -as mkisofs --norock -o img.iso tree", "img.iso"
    if cid == "ISO9660-INTERLEAVE-005":
        pieces(cd, "t/A.DAT", [("abcd"[j // 4] if j % 4 == 0 else "x", 512) for j in range(16)])
        return f"{m} -quiet -o img.iso t", "img.iso"
    if cid == "ISO9660-ZISOFS-009":
        w(cd + "/tree/big.txt", b"".join(b"line %08d\n" % j for j in range(200000))[:2500000])
        return f"{x} -no_rc -outdev z.iso -rockridge on -zisofs level=9:version_2=on:{var}:susp_z2=off -map tree / -set_filter_r --zisofs / -- -commit", "z.iso"
    return None


def build(cid, route, k, var, cd, img):
    """Make the input in cd and run the route's command; returns (exit, message, command)."""
    shutil.rmtree(cd, ignore_errors=True)
    os.makedirs(cd)
    got = new_recipe(cid, var, cd)
    if got:
        cmd, out = got
        rc, msg = run_shell(cd, cmd)
        if os.path.exists(cd + "/" + out):
            os.replace(cd + "/" + out, img)
        elif rc == 0:
            rc, msg = -1, "no image written: " + msg
        return rc, msg, cmd
    how = route["how"]
    cmd = command_of(cid, route, var)
    m = re.search(r"(?:Input|Run): (cat > |mkdir tree)(.*?)\s*(?:; then:|\bThen:)", how, re.S)
    if how.startswith("Same input"):
        m2 = re.search(r"(?:Input|Run): (cat > |mkdir tree)(.*?)\s*(?:; then:|\bThen:)", RECS[cid]["_routes"][0]["how"], re.S)
        m = m2
    if m and cid != "ISO9660-ELTORITO-012":
        script = m.group(1) + m.group(2)
        script = re.sub(r"\n\(fake\.z is[^\n]*\)", "", script)
        script = re.sub(r"(\.|;)\s*$", "", script.strip())
        script = re.sub(r"\s*\((20 bytes|sparse input)[^)]*\)\.?$", "", script)
        rc, msg = run_shell(cd, script)
        if rc:
            return rc, "input script: " + msg, script[:200]
    elif cid == "ISO9660-ELTORITO-012":
        files({"isolinux.bin": pat(2048), "efi.img": pat(4096, 241), **README} if var == "section header" else {"efi.img": pat(4096, 241), **README})(cd)
    elif cid in ("ISO9660-ELTORITO-017", "ISO9660-ELTORITO-018", "ISO9660-ELTORITO-022"):
        names = {"ISO9660-ELTORITO-017": [("boot.bin", 2048), ("a.img", 4096)],
                 "ISO9660-ELTORITO-018": [("boot.bin", 2048), ("a.img", 2048), ("b.img", 4096), ("c.img", 6144), ("d.img", 8192)]}.get(
            cid, [("boot.bin", 2048), ("a.img", 2048), ("b.img", 4096), ("c.img", 6144)])
        files({**{n: pat(s, 251, i) for i, (n, s) in enumerate(names)}, **README})(cd)
    elif cid == "ISO9660-ELTORITO-025":
        files(README)(cd)
        run_shell(cd, "mkdir boot; for i in 1 2; do yes b$i | tr -d '\\n' | head -c 2048 > boot/b$i; done")
    elif cid == "ISO9660-ELTORITO-019":
        files(README)(cd)
        run_shell(cd, "mkdir boot; for i in $(seq -w 1 70); do yes b$i | tr -d '\\n' | head -c 2048 > boot/b$i; done")
    else:
        tree_of(cid, k, var)(cd)
        if cid == "ISO9660-ELTORITO-020" and k == 1:
            w(cd + "/boot.bin", pat(2048))
            os.remove(cd + "/tree/boot.bin")
        if cid == "ISO9660-ELTORITO-024":
            w(cd + "/efi.img", pat(65536, 251, 5))
    words = cmd.split(" ", 1)
    full = cmd
    if cid != "ISO9660-ELTORITO-019":
        full = TOOLS[words[0]] + " " + words[1]
    else:
        full = cmd.replace("makefs -t", TOOLS["makefs"] + " -t")
    if words[0] == "xorriso":
        full = full.replace(TOOLS["xorriso"], TOOLS["xorriso"] + " -no_rc", 1)
    rc, msg = run_shell(cd, full)
    made = next((cd + "/" + n for n in ("out.iso", "z.iso", "img") if os.path.exists(cd + "/" + n)), None)
    if made:
        os.replace(made, img)
    elif rc == 0:
        rc, msg = -1, "no image written: " + msg
    return rc, msg, cmd


# ---- reading ----------------------------------------------------------------------------------------------------------------
def sections(i, path):
    first = i.find(path)
    group = []
    recs = [r for r in i.recs if r.plain.rsplit("/", 1)[0] == first.plain.rsplit("/", 1)[0]]
    n = recs.index(next(r for r in recs if r.o == first.o))
    while True:
        group.append(recs[n])
        if not recs[n].flags & 0x80:
            return group
        n += 1


def spans(i, r):
    """Byte spans (offset, length) of one section's data."""
    fus, gap = i.b[r.o + 26], i.b[r.o + 27]
    if not fus or not gap:
        return [((r.ext + r.xar) * i.bs, r.size)]
    unit = (-(-r.xar // fus))
    out, left = [], r.size
    while left:
        o = (r.ext + unit * (fus + gap)) * i.bs
        n = min(left, fus * i.bs)
        out.append((o, n))
        left -= n
        unit += 1
    return out


def content(i, path):
    return b"".join(i.b[o:o + n] for r in sections(i, path) for o, n in spans(i, r))


def bigcheck(i, path, size, marks):
    """Size and marks of a file whose other bytes are zero."""
    sp = [s for r in sections(i, path) for s in spans(i, r)]
    total = sum(n for _, n in sp)
    out = [] if total == size else [f"{path} has {total} bytes"]
    pos, step = 0, 1 << 24
    for o, n in sp:
        for c in range(0, n, step):
            chunk = bytearray(i.b[o + c:o + c + min(step, n - c)])
            a, z = pos + c, pos + c + len(chunk)
            for off, m in marks:
                for j in range(len(m)):
                    if a <= off + j < z:
                        if chunk[off + j - a] != m[j]:
                            out.append(f"mark {m!r} wrong")
                        chunk[off + j - a] = 0
            if chunk.count(0) != len(chunk):
                out.append(f"non-zero data near {a}")
        pos += n
    return out[:4]


def eq(what, got, want):
    if got == want:
        return []
    if isinstance(got, (bytes, bytearray)):
        return [f"{what}: {len(got)} bytes {bytes(got[:12])!r}..{bytes(got[-8:])!r}"]
    return [f"{what}: {got!r} wanted {want!r}"]


def secs(i, path):
    return [(r.flags & 0x80, r.size) for r in sections(i, path)]


def rootnames(i):
    return [r.plain for r in i.recs[2:]]


def file_checks(cid, k, i):
    o = []
    if cid == "ISO9660-FILE-001":
        o += eq("A.DAT", content(i, "A.DAT"), b"A" * 3000) + eq("rest", i.b[i.find("A.DAT").ext * 2048 + 3000:i.find("A.DAT").ext * 2048 + 4096], b"Z" * 1096)
    elif cid == "ISO9660-FILE-002":
        e = i.find("E.DAT")
        o += eq("names", rootnames(i), ["/A.DAT;1", "/E.DAT;1"]) + eq("E size", e.size, 0) + eq("A", content(i, "A.DAT"), b"A" * 2048)
        o += eq("E location 0", e.ext, 0) if k else ([] if e.ext * 2048 >= len(i.b) else [f"E location {e.ext:#x} inside the image"])
    elif cid == "ISO9660-FILE-003":
        r = [i.find(n) for n in ("A1.DAT", "A2.DAT", "B.DAT")]
        o += eq("sizes", [x.size for x in r], [0, 0, 3000]) + eq("B", content(i, "B.DAT"), b"B" * 3000)
        if len({x.ext for x in r}) != 1:
            o.append(f"locations differ: {[x.ext for x in r]}")
    elif cid == "ISO9660-FILE-004":
        r = [i.find(n) for n in ("A.DAT", "B.DAT", "D/C.DAT")]
        if len({x.ext for x in r}) != 1:
            o.append(f"locations differ: {[x.ext for x in r]}")
        want = [3000, 1000 if k == 3 else 3000, 3000]
        o += eq("sizes", [x.size for x in r], want)
        for n, s in zip(("A.DAT", "B.DAT", "D/C.DAT"), want):
            o += eq(n, content(i, n), b"A" * s)
    elif cid == "ISO9660-FILE-005":
        if k == 0:
            e = [i.find(n).ext for n in ("A.DAT", "B.DAT", "C.DAT")]
            o += [] if e[0] > e[1] > e[2] else [f"extents {e}"]
            for n in "ABC":
                o += eq(n, content(i, n + ".DAT"), n.encode() * 2048)
        else:
            o += eq("C", content(i, "C.DAT"), b"moved!!\n") + eq("C block", i.find("C.DAT").ext, 10) + eq("root", i.recs[0].ext, 18)
    elif cid in ("ISO9660-FILE-006", "ISO9660-FILE-007"):
        size = 1 << 31 if cid == "ISO9660-FILE-006" else BIG - 1 - k
        o += eq("sections", secs(i, "BIG.DAT"), [(0, size)]) + bigcheck(i, "BIG.DAT", size, ((size - 4, b"END\n"),))
    elif cid == "ISO9660-FILE-008":
        if k < 2:
            o += eq("sections", secs(i, "BIG.DAT"), [(0x80, 0xFFFFF800), (0, 2048)]) + bigcheck(i, "BIG.DAT", BIG, MARKS4)
        else:
            o += eq("names", rootnames(i), ["/A.DAT;1"] * 3) + eq("A", content(i, "A.DAT"), fill(("A", 2048), ("B", 4096), ("C", 1000)))
    elif cid == "ISO9660-FILE-009":
        o += eq("names", rootnames(i), ["/A.DAT;1"] * 2) + eq("A", content(i, "A.DAT"), fill(("A", 3000), ("B", 5000)))
    elif cid == "ISO9660-FILE-010":
        o += eq("A", content(i, "A.DAT"), fill(("C", 2048), ("A", 2048))) + eq("C", content(i, "C.DAT"), b"B" * 2048)
    elif cid == "ISO9660-FILE-011":
        o += eq("A", content(i, "A.DAT"), b"A" * 4096) + eq("C", content(i, "C.DAT"), b"A" * 2048) + eq("names", rootnames(i), ["/A.DAT;1", "/A.DAT;1", "/C.DAT;1"])
    elif cid == "ISO9660-FILE-012":
        if k == 0:
            o += eq("sections", secs(i, "BIG.DAT"), [(0x80, 0xFFFFF800), (0x80, 0xFFFFF800), (0, 0)])
            o += bigcheck(i, "BIG.DAT", 8589930496, ((0, b"HEAD"), (4294965248, b"SEC2"), (8589930492, b"END\n")))
        else:
            o += eq("names", rootnames(i), ["/A.DAT;1"] * 3 + ["/D.DAT;1"] * 3 + ["/G.DAT;1"] * 3)
            o += eq("A", content(i, "A.DAT"), fill(("A", 2048), ("C", 1000))) + eq("D", content(i, "D.DAT"), fill(("E", 2048), ("F", 1000)))
            o += eq("G", content(i, "G.DAT"), fill(("G", 2048), ("H", 2048)))
    elif cid == "ISO9660-FILE-013":
        s = sections(i, "BIG.DAT")
        o += eq("first record ends at", s[0].o % 2048 + s[0].len, 2042) + eq("second at sector start", s[1].o % 2048, 0) + eq("sections", len(s), 2)
        o += eq("padding", i.b[s[0].o + s[0].len:s[0].o + s[0].len + 6], bytes(6))
        if k < 2:
            o += bigcheck(i, "BIG.DAT", BIG, MARKS4)
        else:
            o += eq("BIG", content(i, "BIG.DAT"), fill(("B", 2048), ("C", 1000)))
    elif cid == "ISO9660-FILE-014":
        o += eq("sections", len(sections(i, "F000.DAT")), 102) + eq("records", len(rootnames(i)), 102)
        o += eq("F000", content(i, "F000.DAT"), b"".join(bytes([n + 1]) * 2048 for n in range(102)))
        o += eq("record lengths", {r.len for r in i.recs[2:]}, {44})
    elif cid == "ISO9660-FILE-015":
        s = sections(i, "BigFileWithLongName.dat")
        o += eq("sections", [r.size for r in s], [0xFFFFF800, 2048])
        for n, r in enumerate(s):
            sig = [e[0] for e in r.sue]
            if not {"NM", "PX", "TF"} <= set(sig):
                o.append(f"section {n} entries {sig}")
                continue
            px, tf = i.ent(r, "PX")[1], i.ent(r, "TF")[1]
            o += eq(f"mode {n}", le32(i.b, px + 4), 0o100640) + eq(f"name {n}", r.nm, b"BigFileWithLongName.dat")
            fl = i.b[tf + 4]
            mt = tf + 5 + (7 if fl & 1 else 0)
            o += eq(f"mtime {n}", i.b[mt:mt + 7], bytes([101, 2, 3, 4, 5, 6, 0]))
        o += bigcheck(i, "BigFileWithLongName.dat", BIG, MARKS4)
    elif cid == "ISO9660-INTERLEAVE-001":
        o += eq("A", content(i, "A.DAT"), fill(("a", 2048), ("b", 2048), ("c", 1000))) + eq("B", content(i, "B.DAT"), fill(("p", 2048), ("q", 500)))
        o += eq("C", content(i, "C.DAT"), fill(("d", 2048), ("e", 2048), ("f", 2048), ("g", 100)))
    elif cid == "ISO9660-INTERLEAVE-002":
        o += eq("A", content(i, "A.DAT"), fill(("a", 2048), ("b", 2048), ("c", 904))) + eq("fus gap", (i.b[i.find("A.DAT").o + 26], i.b[i.find("A.DAT").o + 27]), (1, 0))
    elif cid == "ISO9660-INTERLEAVE-003":
        o += eq("A", content(i, "A.DAT"), fill(("a", 2048), ("b", 1000)))
    elif cid == "ISO9660-XAR-001":
        o += eq("A", content(i, "A.DAT"), b"A" * 2999 + b"E") + eq("xar", i.find("A.DAT").xar, 1)
    elif cid == "ISO9660-XAR-002":
        if k == 0:
            r = i.find("A.DAT")
            o += eq("A", content(i, "A.DAT"), b"D" * 3000) + eq("xar", r.xar, 2) + eq("LEN_AU", i.b[r.ext * 2048 + 246:r.ext * 2048 + 250], b"\xb8\x0b\x0b\xb8")
        else:
            r = i.find("HELLO.TXT")
            o += eq("bs", i.bs, 512) + eq("xar", r.xar, 1) + eq("ext", r.ext, 97) + eq("HELLO", content(i, "HELLO.TXT"), b"hello\n")
            o += eq("version", i.b[r.ext * 512 + 180], 1) + eq("LEN_AU", i.b[r.ext * 512 + 246:r.ext * 512 + 250], bytes(4))
            o += eq("rest of record", i.b[r.ext * 512 + 78:r.ext * 512 + 180], bytes(102))
    elif cid == "ISO9660-XAR-003":
        o += eq("A", content(i, "A.DAT"), fill(("A", 2048), ("B", 4096), ("C", 1000))) + eq("xar lengths", [r.xar for r in sections(i, "A.DAT")], [1, 2, 3])
    elif cid == "ISO9660-XAR-004":
        r = i.find("A.DAT")
        a = r.ext * 2048
        o += eq("A", content(i, "A.DAT"), b"A" * 1000) + eq("date", r.date, bytes([120, 5, 6, 7, 8, 9, 0]))
        o += eq("creation", i.b[a + 10:a + 27], b"1999010203040500\0") + eq("modification", i.b[a + 27:a + 44], b"2001030405060700\0")
    else:
        raise KeyError("no check")
    return o


def zf(i, path):
    r = i.find(path)
    for s, o, n, a in r.sue:
        if s in ("ZF", "Z2"):
            return r, s, i.b[o:o + n]
    return r, None, None


def unz(d, v2):
    if not v2:
        if d[:8] != bytes.fromhex("37e45396c9dbd607"):
            raise ValueError("v1 magic " + d[:8].hex())
        size, hs, lg = struct.unpack_from("<IBB", d, 8)
        fmt, w_ = "<%dI", 4
    else:
        if d[:8] != bytes.fromhex("ef2255a1bc1b95a0"):
            raise ValueError("v2 magic " + d[:8].hex())
        ver, hs, alg, lg, size = struct.unpack_from("<BBBBQ", d, 8)
        fmt, w_ = "<%dQ", 8
    bs = 1 << lg
    n = -(-size // bs)
    ptr = struct.unpack_from(fmt % (n + 1), d, hs * 4)
    out, zero = [], bytes(bs)
    for j in range(n):
        c = d[ptr[j]:ptr[j + 1]]
        out.append(zlib.decompress(c) if c else zero[:min(bs, size - j * bs)])
    info = dict(size=size, hs=hs * 4, lg=lg, blocks=n, ptr=ptr)
    return b"".join(out), info


def zisofs_one(i, path, want, lg, version=1, sig="ZF", ptr_checks=None):
    r, s, e = zf(i, path)
    if s is None:
        return [f"{path} has no ZF/Z2 ({[x[0] for x in r.sue]})"]
    out = eq("signature", s, sig) + eq("entry length, version", (e[2], e[3]), (16, version)) + eq("algorithm", bytes(e[4:6]), b"pz" if version == 1 else b"PZ")
    if version == 1:
        out += eq("ZF header size/4, log2", (e[6], e[7]), (4, lg)) + eq("ZF size", struct.unpack_from("<I", e, 8)[0], len(want))
        out += eq("ZF size BE", struct.unpack_from(">I", e, 12)[0], len(want))
    else:
        out += eq("ZF header size/4, log2", (e[6], e[7]), (6, lg)) + eq("ZF size", struct.unpack_from("<Q", e, 8)[0], len(want))
    st = i.data(r)
    got, info = unz(st, version == 2)
    out += eq("header size", info["hs"], 16 if version == 1 else 24) + eq("header log2", info["lg"], lg) + eq("header size field", info["size"], len(want))
    if got != want:
        out.append(f"{path} unpacks to {len(got)} other bytes")
    out += eq("last pointer is the stored length", info["ptr"][-1], len(st))
    if ptr_checks:
        out += ptr_checks(info)
    return out


def zisofs_checks(cid, k, var, i):
    cnt = lambda blocks, first: lambda x: eq("blocks", x["blocks"], blocks) + eq("pointers", len(x["ptr"]), blocks + 1) + eq("first pointer", x["ptr"][0], first)
    if cid == "ISO9660-ZISOFS-001":
        return zisofs_one(i, "big.txt", T(100000), 15, ptr_checks=cnt(4, 36))
    if cid == "ISO9660-ZISOFS-002":
        k128 = var and "128" in var
        lg = 17 if k128 else 16
        return zisofs_one(i, "big.txt", T(200000), lg, ptr_checks=cnt(2, 28) if k128 else cnt(4, 36)) + \
            zisofs_one(i, "exact.txt", T(262144), lg, ptr_checks=cnt(2, 28) if k128 else cnt(4, 36))
    if cid == "ISO9660-ZISOFS-003":
        return zisofs_one(i, "holes.bin", T(32768) + bytes(32768) + T(32768) + bytes(1696), 15,
                          ptr_checks=lambda x: cnt(4, 36)(x) + eq("P2=P1, P4=P3", (x["ptr"][2] == x["ptr"][1], x["ptr"][4] == x["ptr"][3]), (True, True)))
    if cid == "ISO9660-ZISOFS-004":
        r, s, e = zf(i, "empty.bin")
        o = zisofs_one(i, "empty.bin", b"", 15, ptr_checks=cnt(0, 20))
        return o + eq("stored", i.data(r).hex(), "37e45396c9dbd60700000000040f000014000000")
    if cid == "ISO9660-ZISOFS-005":
        r, s, e = zf(i, "fake.z")
        got, info = unz(i.data(r), False)
        return eq("no ZF", s, None) + eq("stream expands to T(100000)", got == T(100000), True) + ([] if r.size != 100000 else ["size is 100000"])
    if cid == "ISO9660-ZISOFS-006":
        return zisofs_one(i, "big.txt", T(200000), 17, 2, "Z2" if var == "susp_z2=on" else "ZF", cnt(2, 48))
    if cid == "ISO9660-ZISOFS-007":
        want_size = 4294971392
        r, s, e = zf(i, "huge.bin")
        if s is None:
            return ["no ZF/Z2"]
        o = eq("signature", s, "Z2" if var == "susp_z2=on" else "ZF") + eq("len ver", (e[2], e[3]), (16, 2)) + eq("alg", bytes(e[4:6]), b"PZ")
        o += eq("hs lg", (e[6], e[7]), (6, 17)) + eq("size", struct.unpack_from("<Q", e, 8)[0], want_size)
        st = i.data(r)
        ptr = struct.unpack_from("<32770Q", st, 24)
        o += eq("magic", st[:8].hex(), "ef2255a1bc1b95a0") + eq("header size field", struct.unpack_from("<Q", st, 12)[0], want_size)
        o += eq("first pointer", ptr[0], 262184) + eq("zero-length blocks", len(set(ptr[:-1])), 1) + eq("last pointer", ptr[-1], len(st))
        o += eq("last block", zlib.decompress(st[ptr[-2]:ptr[-1]]), b"zisofs2 marker\n".ljust(4096, b"\0"))
        o += [] if len(i.b) < 2 << 20 else [f"image {len(i.b)} bytes"]
        return o
    if cid == "ISO9660-ZISOFS-009":
        lg, blocks, first, last = {"256k": (18, 10, 112, 140704), "512k": (19, 5, 72, 402848), "1m": (20, 3, 56, 402848)}[var.split("=")[1]]
        want = b"".join(b"line %08d\n" % j for j in range(200000))[:2500000]
        return zisofs_one(i, "big.txt", want, lg, 2, "ZF", lambda x: cnt(blocks, first)(x) + eq("last block", x["size"] - (x["blocks"] - 1) * (1 << lg), last))
    if cid == "ISO9660-ZISOFS-008":
        import random
        return zisofs_one(i, "mixed.bin", random.Random(1).randbytes(32768) + T(98304), 15,
                          ptr_checks=lambda x: cnt(4, 36)(x) + ([] if x["ptr"][1] - x["ptr"][0] > 32768 else ["first block not longer than the block size"]))
    raise KeyError("no check")


# ---- El Torito --------------------------------------------------------------------------------------------------------------
def catalog(i):
    b = i.b
    br = 17 * 2048
    if b[br] != 0 or b[br + 1:br + 6] != b"CD001" or b[br + 7:br + 39] != b"EL TORITO SPECIFICATION".ljust(32, b"\0"):
        return None
    c = i.cat()
    v = b[c:c + 32]
    if v[0] != 1 or v[30:32] != b"\x55\xaa" or sum(struct.unpack("<16H", v)) & 0xFFFF:
        raise ValueError("validation entry " + v.hex())

    def entry(o, plat):
        return dict(plat=plat, ind=b[o], media=b[o + 1], seg=struct.unpack_from("<H", b, o + 2)[0], type=b[o + 4],
                    count=struct.unpack_from("<H", b, o + 6)[0], lba=le32(b, o + 8), crit=b[o + 12], ext=[])
    out = [entry(c + 32, v[1])]
    o = c + 64
    heads = []
    while b[o] in (0x90, 0x91):
        h, plat, n = b[o], b[o + 1], struct.unpack_from("<H", b, o + 2)[0]
        heads.append((h, plat, n))
        o += 32
        for _ in range(n):
            e = entry(o, plat)
            o += 32
            if e["media"] & 0x20:
                while True:
                    x = b[o:o + 32]
                    e["ext"].append(x)
                    o += 32
                    if x[0] != 0x44 or not x[1] & 0x20:
                        break
            out.append(e)
        if h == 0x91:
            break
    return out, heads, c


def E(path, count=4, plat=0, media=0, ind=0x88, seg=0, size=None, data=None, crit=None, type=0):
    return dict(path=path, count=count, plat=plat, media=media, ind=ind, seg=seg, size=size if size is not None else count * 512, data=data, crit=crit, type=type)


def boot_checks(i, want, heads=None):
    got = catalog(i)
    if got is None:
        return ["no El Torito boot record"]
    ents, hd, c = got
    o = eq("number of entries", len(ents), len(want))
    for n, (g, x) in enumerate(zip(ents, want)):
        for f in ("plat", "ind", "media", "seg", "count", "type"):
            o += eq(f"entry {n} {f}", g[f], x[f])
        if x["path"] is not None:
            r = i.find(x["path"])
            o += eq(f"entry {n} lba", g["lba"], r.ext)
        if x["data"] is not None:
            d = i.b[g["lba"] * 2048:g["lba"] * 2048 + x["size"]]
            o += [] if d[:len(x["data"])] == x["data"] and len(d) == x["size"] else [f"entry {n} image content differs ({len(d)} bytes)"]
        elif g["lba"] * 2048 + x["size"] > len(i.b):
            o.append(f"entry {n} image of {x['size']} bytes runs past the image end")
    if heads is not None:
        o += eq("headers", hd, heads)
    return o


def listing(i, want):
    return eq("listing", sorted(r.rr.lstrip("/") for r in i.recs if not r.flags & 2), sorted(want))


def elt_checks(cid, k, var, i, writer):
    base = ["boot.bin", "boot.cat", "readme.txt"]
    if cid == "ISO9660-ELTORITO-025":
        want = [E(None, data=b"b2" * 1024), E(None, data=b"b1" * 1024)]
        o = boot_checks(i, want, [(0x90, 0, 1)]) + listing(i, ["readme.txt"])
        ents, hd, c = catalog(i)
        o += eq("b1 after b2 (blocks)", ents[1]["lba"] - ents[0]["lba"], 4) if len(ents) == 2 else []
        return o + eq("slots after the section entry", i.b[c + 128:c + 2048], bytes(1920))
    if cid == "ISO9660-ELTORITO-026":
        got = catalog(i)
        ents, hd, c = got
        e = ents[0]
        o = eq("entries", (len(ents), hd), (1, [])) + eq("entry", [e[f] for f in ("plat", "ind", "media", "seg", "count", "lba")], [0, 0x88, 0, 0, 4, 26])
        o += eq("image", i.b[26 * 2048:27 * 2048], pat(2048)) + eq("block size, volume space", (i.bs, le32(i.b, i.pvd + 80)), (512, 712))
        f = {r.plain: r for r in i.recs if not r.flags & 2}
        o += eq("files", sorted(f), ["/BOOT.CAT;1", "/BOOT.IMG;1", "/HELLO.TXT;1"]) + eq("BOOT.IMG block", f["/BOOT.IMG;1"].ext, 104)
        return o + eq("BOOT.IMG", i.data(f["/BOOT.IMG;1"]), pat(2048)) + eq("HELLO.TXT", i.data(f["/HELLO.TXT;1"]), b"hello\n") + eq("BOOT.CAT", f["/BOOT.CAT;1"].size, 2048)
    B = lambda c=4, **kw: E("boot.bin", c, data=pat(kw.pop("flen", 2048))[:kw.get("size", c * 512)], **kw)
    abc = lambda nm, mod, **kw: E(nm + ".bin", data=pat(2048, mod), **kw)
    if cid == "ISO9660-ELTORITO-001":
        return boot_checks(i, [B()], []) + listing(i, base) + eq("boot.cat size", i.find("boot.cat").size, 2048) + eq("zero after", i.b[i.cat() + 64:i.cat() + 2048], bytes(1984))
    if cid == "ISO9660-ELTORITO-002":
        br = 17 * 2048
        return eq("record", i.b[br + 7:br + 39], b"ACME BOOT SYSTEM".ljust(32, b"\0")) + listing(i, base)
    if cid in ("ISO9660-ELTORITO-003", "ISO9660-ELTORITO-004"):
        return boot_checks(i, [B(ind=0 if cid == "ISO9660-ELTORITO-003" else 0x80)], []) + listing(i, base)
    if cid == "ISO9660-ELTORITO-005":
        c = 5
        return boot_checks(i, [E("boot.bin", c, data=pat(4096)[:c * 512])]) + listing(i, base)
    if cid == "ISO9660-ELTORITO-006":
        c = 4 if k == 2 else {"4": 4, "1": 1, "full": 65535}[var]
        f = 33555456 if var == "full" and k != 2 else 8192
        nm = "boot.catalog" if writer == "bsdtar" else "boot.cat"
        o = boot_checks(i, [E("boot.bin", c, data=pat(8192)[:c * 512])]) + eq("file length", i.find("boot.bin").size, f)
        return o + listing(i, ["boot.bin", nm, "readme.txt"])
    if cid == "ISO9660-ELTORITO-007":
        o = boot_checks(i, [B(), E("efi.img", 0, 0xEF, size=0)], [(0x91, 0xEF, 1)]) + eq("efi.img", i.find("efi.img").size, 33554432)
        return o + eq("efi head", i.data(i.find("efi.img"))[:2048], pat(2048, 241))
    if cid == "ISO9660-ELTORITO-008":
        if k in (2, 3):
            o = boot_checks(i, [E("floppy.img", 1, media=1, size=1228800, data=pat(1228800))])
            f = i.find("floppy.img")
            o += eq("listed length", f.size, 1228800 if k == 2 else 1048576)
            return o + listing(i, ["floppy.img", "filler.dat", "boot.catalog"]) + eq("after the file", i.find("filler.dat").ext >= f.ext + 600, True)
        s = int(var)
        o = boot_checks(i, [E("floppy.img", 1, media={1228800: 1, 1474560: 2, 2949120: 3}[s], size=s, data=pat(s))])
        return o + listing(i, ["floppy.img", "boot.cat", "readme.txt"])
    if cid == "ISO9660-ELTORITO-009":
        d = bytearray(pat(1032192))
        d[:512] = bytes(512)
        d[446:462] = bytes.fromhex("80010100830f3f013f000000a1070000")
        d[510:512] = b"\x55\xaa"
        return boot_checks(i, [E("hd.img", 1, media=4, type=0x83, size=1032192, data=bytes(d))]) + listing(i, ["hd.img", "boot.cat", "readme.txt"])
    if cid == "ISO9660-ELTORITO-010":
        return boot_checks(i, [abc("a", 251, seg=0x1000), abc("b", 241, seg=0x2000)]) + listing(i, ["a.bin", "b.bin", "c.bin", "boot.cat", "readme.txt"])
    if cid == "ISO9660-ELTORITO-011":
        return boot_checks(i, [B(plat={"PPC": 1, "Mac": 2}[var])], []) + listing(i, base)
    if cid == "ISO9660-ELTORITO-012":
        if var == "validation entry":
            return boot_checks(i, [E("efi.img", 8, 0xEF, data=pat(4096, 241))], []) + listing(i, ["efi.img", "boot.cat", "readme.txt"])
        return boot_checks(i, [E("isolinux.bin", data=pat(2048)), E("efi.img", 8, 0xEF, data=pat(4096, 241))], [(0x91, 0xEF, 1)]) + \
            listing(i, ["isolinux.bin", "efi.img", "boot.cat", "readme.txt"])
    if cid in ("ISO9660-ELTORITO-013", "ISO9660-ELTORITO-015"):
        two = [E("isolinux.bin", data=pat(2048)), E("efi.img", 8, 0xEF, data=pat(4096, 241))]
        rec = bytes.fromhex("8800002000000400100000000000000000000000000000000000000000000000")
        if cid == "ISO9660-ELTORITO-013":
            return boot_checks(i, two, [(0x91, 0xEF, 1)]) + listing(i, ["isolinux.bin", "efi.img", "boot.cat", "readme.txt"])
        if k == 0:
            return boot_checks(i, two, [(0x91, 0xEF, 1)]) + eq("slot 4", i.b[i.cat() + 128:i.cat() + 160], rec)
        return boot_checks(i, [B()], []) + eq("slot 2", i.b[i.cat() + 64:i.cat() + 96], rec)
    if cid == "ISO9660-ELTORITO-014":
        return boot_checks(i, [abc("a", 251), abc("b", 241, plat=0xEF), abc("c", 239, plat=1)], [(0x90, 0xEF, 1), (0x91, 1, 1)])
    if cid == "ISO9660-ELTORITO-016":
        return boot_checks(i, [abc("a", 251), abc("b", 241, ind=0), abc("c", 239)], [(0x91, 0, 2)])
    img = lambda nm, c, add, size, **kw: E(nm, c, data=pat(size, 251, add), **kw)
    first = img("boot.bin", 4, 0, 2048)
    if cid == "ISO9660-ELTORITO-017":
        return boot_checks(i, [first, img("a.img", 8, 1, 4096, plat=0xEF, media=int(var, 16))], [(0x91, 0xEF, 1)])
    if cid == "ISO9660-ELTORITO-018":
        second = img("a.img", 4, 1, 2048, plat=0xEF, media=0x20)
        last = img("d.img", 16, 4, 8192, plat=0xEF)
        o = boot_checks(i, [first, second, last], [(0x91, 0xEF, 2)])
        ents = catalog(i)[0]
        want = [b"\x44\x20" + b"A" * 30, b"\x44\x00" + b"B" * 30]
        o += eq("extensions", [bytes(x) for x in ents[1]["ext"]] if len(ents) > 1 else None, want) + eq("criteria", ents[1]["crit"] if len(ents) > 1 else None, 1)
        files_ = ["boot.bin", "a.img", "b.img", "c.img", "boot.cat", "readme.txt"] + (["d.img"] if cid == "ISO9660-ELTORITO-018" else [])
        return o + listing(i, files_)
    if cid == "ISO9660-ELTORITO-019":
        names = [1] + list(range(70, 1, -1))
        want = [E(None, data=(b"b%02d" % x * 700)[:2048]) for x in names]
        o = boot_checks(i, want, [(0x91, 0, 69)]) + listing(i, ["readme.txt"])
        ents, hd, c = catalog(i)
        lbas = [e["lba"] for e in ents]
        order = sorted(range(70), key=lambda j: lbas[j])
        o += eq("image order by block", [names[j] for j in order], list(range(70, 0, -1)))
        o += eq("blocks consecutive", sorted(lbas), list(range(c // 2048 + 2, c // 2048 + 72)))
        return o
    if cid == "ISO9660-ELTORITO-020":
        o = boot_checks(i, [E(None, data=pat(2048))])
        lba = catalog(i)[0][0]["lba"]
        o += eq("files at the LBA", [r.rr for r in i.recs if r.ext == lba and not r.flags & 2], [])
        return o + listing(i, ["readme.txt"] + (["boot.cat"] if k == 0 else []))
    if cid == "ISO9660-ELTORITO-021":
        o = boot_checks(i, [E("boot.bin", 4, data=pat(4096)[:2048]), E("boot.bin", 8, 0xEF, data=pat(4096))])
        return o + listing(i, base)
    if cid == "ISO9660-ELTORITO-022":
        o = boot_checks(i, [first, img("a.img", 4, 1, 2048, plat=0xEF)], [(0x90, 0xEF, 1), (0x90, 0xEF, 0), (0x91, 0xEF, 0)])
        return o + listing(i, ["boot.bin", "a.img", "b.img", "c.img", "boot.cat", "readme.txt"])
    if cid == "ISO9660-ELTORITO-023":
        s18 = 18 * 2048
        o = eq("descriptor types", [i.b[v * 2048] for v in i.vds], [1, 0, 0, 255]) + eq("second record", i.b[s18 + 7:s18 + 39], b"OTHER BOOT SYSTEM".ljust(32, b"\0"))
        o += eq("rest zero", i.b[s18 + 39:s18 + 2048], bytes(2009))
        return o + boot_checks(i, [B()]) + listing(i, base)
    if cid == "ISO9660-ELTORITO-024":
        e = i.b[446 + 16:446 + 32]
        start = le32(e, 8)
        o = boot_checks(i, [first, E(None, 128, 0xEF, data=pat(65536, 251, 5))], [(0x91, 0xEF, 1)]) + listing(i, base)
        ents = catalog(i)[0]
        o += eq("MBR partition 2 (start/4, sectors, type)", (start // 4, start % 4, le32(e, 12), e[4]), (ents[-1]["lba"], 0, 128, 0xEF))
        o += [] if ents[-1]["lba"] >= le32(i.b, i.pvd + 80) else ["image lies inside the volume"]
        return o
    raise KeyError("no check")


# ---- driver -----------------------------------------------------------------------------------------------------------------
RECS = {}
for line in open(A.repo + "/catalog/iso9660/cases.jsonl", encoding="utf-8"):
    r = json.loads(line)
    b = r.get("build")
    r["_routes"] = b if isinstance(b, list) else [b]
    RECS[r["id"]] = r


def variants(cid, route):
    w_ = route.get("writer")
    if cid == "ISO9660-ELTORITO-006":
        return {"xorriso": ["4", "1", "full"], "mkisofs": ["4", "1"]}.get(w_, [""])
    if cid == "ISO9660-ELTORITO-008":
        return [""] if w_ in ("bsdtar", None) else ["1474560", "1228800", "2949120"]
    if cid == "ISO9660-ELTORITO-011":
        return ["PPC", "Mac"]
    if cid == "ISO9660-ELTORITO-012":
        return ["validation entry", "section header"]
    if cid == "ISO9660-ELTORITO-017":
        return ["40", "80", "c0"]
    if cid == "ISO9660-ZISOFS-009":
        return ["block_size_v2=256k", "block_size_v2=512k", "block_size_v2=1m"]
    if cid == "ISO9660-ZISOFS-002":
        return ["block_size=64k", "block_size=128k"]
    if cid in ("ISO9660-ZISOFS-006", "ISO9660-ZISOFS-007"):
        return ["susp_z2=off", "susp_z2=on"]
    return [""]


def base_route(cid, k, route):
    """(case, route index, route) whose writer image an edit starts from."""
    b = route["base"]
    if b.startswith("ISO9660-"):
        bid = b
        r0 = RECS[bid]["_routes"]
        x = next((x for x in r0 if x["by"] == "writer"), r0[0])
        return bid, 0, x
    return cid, k, route


def one(cid, k, var):
    route = RECS[cid]["_routes"][k]
    tag = f"{cid}.{k}" + (("." + re.sub(r"[^\w=]+", "_", var)) if var else "")
    cd, img = f"{A.out}/work/{tag}.d", f"{A.out}/work/{tag}.iso"
    writer = route.get("writer", "field-edit")
    check_writer = writer
    notes = []
    if os.path.exists(img):
        os.remove(img)
    if route["by"] == "writer":
        rc, msg, cmd = build(cid, route, k, var, cd, img)
    else:
        bid, bk, br = base_route(cid, k, route)
        check_writer = br.get("writer", "xorriso")
        src = f"{A.out}/work/{tag}.base.iso"
        if bid == "ISO9660-BLOCK-001":
            shutil.rmtree(cd, ignore_errors=True)
            os.makedirs(cd + "/t")
            w(cd + "/t/HELLO.TXT", b"hello\n")
            cmd = TOOLS["mkisofs"] + " -quiet -o base.iso t"
            rc, msg = run_shell(cd, cmd)
            if rc == 0:
                apply(cd + "/base.iso", src, br["edits"], [])
            cmd += " + edits of ISO9660-BLOCK-001"
        else:
            br2 = br
            if br["by"] != "writer":
                br2 = br
            rc, msg, cmd = build(bid, br2, bk, var if cid == "ISO9660-ELTORITO-008" else "", cd, src)
        if rc == 0:
            try:
                edits = route["edits"]
                if cid == "ISO9660-ELTORITO-017":
                    edits = [dict(edits[0], value=var)]
                apply(src, img, edits, notes)
            except Exception as e:
                return writer, rc, "no-edit", f"{type(e).__name__}: {e}"[:300], cmd
        cmd = "EDIT of: " + cmd
    if rc != 0 or not os.path.exists(img):
        return writer, rc, "refused", msg, cmd
    try:
        i = Iso(img)
        area = cid.split("-")[1]
        if area == "ELTORITO":
            bad = elt_checks(cid, k, var, i, check_writer)
        elif area == "ZISOFS":
            bad = zisofs_checks(cid, k, var, i)
        elif cid == "ISO9660-INTERLEAVE-004":
            want = b"".join(c.encode() * n for c, n in (("a", 2048), ("b", 2048), ("c", 2048), ("Z", 2048), ("d", 2048), ("e", 2048), ("f", 2048), ("g", 100)))
            bad = eq("names", [r.plain for r in i.recs[2:]], ["/A.DAT;1"] * 3) + eq("content", content(i, "/A.DAT"), want) + eq("sections", secs(i, "/A.DAT"), [(0x80, 6144), (0x80, 2048), (0, 6244)])
        elif cid == "ISO9660-INTERLEAVE-005":
            bad = eq("block size", i.bs, 512) + eq("names", [r.plain for r in i.recs[2:]], ["/A.DAT;1"]) + eq("content", content(i, "/A.DAT"), b"a" * 512 + b"b" * 512 + b"c" * 512 + b"d" * 188)
        else:
            bad = file_checks(cid, k, i)
    except Exception as e:
        import traceback
        tb = traceback.extract_tb(e.__traceback__)[-1]
        bad = [f"{type(e).__name__}: {e} (line {tb.lineno})"]
    gaps = option_gaps(route, cmd) if route["by"] == "writer" else []
    note = f"options not in the how command: {gaps}" if gaps else ""
    if route["by"] == "writer":
        note = (note + " " + msg).strip()
    # keep the image sparse; delete it above 1 GiB allocated; drop the input tree
    subprocess.run(["fallocate", "-d", img])
    if os.stat(img).st_blocks * 512 > 1 << 30:
        os.remove(img)
        note += " [image deleted: over 1 GiB allocated]"
    return writer, rc, "wrong" if bad else "ok", ("; ".join(bad) + " | " if bad else "") + note, cmd


def main():
    os.umask(0o022)
    os.makedirs(A.out + "/work", exist_ok=True)
    only = set(filter(None, A.only.split(",")))
    todo, expected = [], 0
    for cid, r in sorted(RECS.items()):
        if r.get("area") not in ("file", "zisofs", "eltorito") or r["status"] == "retired":
            continue
        if only and cid not in only:
            continue
        for k, route in enumerate(r["_routes"]):
            for var in variants(cid, route):
                todo.append((cid, k, var))
        expected += len(r["_routes"])
    res = A.out + ("/results.only.tsv" if only else "/results.tsv")
    rows = []
    for cid, k, var in todo:
        try:
            row = one(cid, k, var)
        except Exception as e:
            import traceback
            tb = traceback.extract_tb(e.__traceback__)[-1]
            row = (RECS[cid]["_routes"][k].get("writer", "field-edit"), "-", "not-runnable", f"{type(e).__name__}: {e} (line {tb.lineno})", "")
        shutil.rmtree(f"{A.out}/work/" + f"{cid}.{k}" + (("." + re.sub(r"[^\w=]+", "_", var)) if var else "") + ".d", ignore_errors=True)
        for f in os.listdir(A.out + "/work"):
            if f.endswith(".base.iso"):
                os.remove(A.out + "/work/" + f)
        rows.append((RECS[cid]["id"], f"{k}:{var}" if var else str(k)) + row)
        with open(res, "w", encoding="utf-8", errors="replace") as h:
            h.write("id\troute\twriter\texit\tcheck\tmessage\tcommand\n")
            for x in rows:
                h.write("\t".join(str(v).replace("\t", " ").replace("\n", " ").replace(A.out + "/work/", "")[:600] for v in x) + "\n")
    got = len({(x[0], x[1].split(":")[0]) for x in rows})
    if got != expected:
        sys.exit(f"self-check failed: {got} routes with a row, {expected} in the records")
    print(" ".join(f"{a}={b}" for a, b in sorted(collections.Counter(x[4] for x in rows).items())), f"rows={len(rows)} routes={got}")


main()
