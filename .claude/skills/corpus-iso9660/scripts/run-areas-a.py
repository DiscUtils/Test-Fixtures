#!/usr/bin/env python3
"""Run the build routes of areas volume, tree, joliet, session once and check each image for the form its record claims.

    python3 -I run-areas-a.py REPO_ROOT OUT_DIR [ID,ID]      (WSL, root; OUT_DIR e.g. /root/iso9660-areas-a)

Writes OUT_DIR/results.tsv; images stay in OUT_DIR/work. Self-check: the routes run are counted against the records'
build lists and variants. Exit 2 on anything it cannot do.
"""
import json, mmap, os, re, shutil, struct, subprocess, sys

ROOT, OUT = sys.argv[1], sys.argv[2]
ONLY = set(filter(None, (sys.argv[3] if len(sys.argv) > 3 else "").split(",")))
sys.path.insert(0, ROOT + "/.claude/skills/corpus-iso9660/scripts")
sys.dont_write_bytecode = True
import isoparse
from isoparse import le32

X = "/opt/corpus/tools/xorriso-1.5.8.pl02/bin/xorriso"
M = "/opt/corpus/src/schilytools-2024-03-21/mkisofs/OBJ/x86_64-linux-gcc/mkisofs"
AREAS = ("volume", "tree", "joliet", "session")
EXTRA = ("ISO9660-DIR-011", "ISO9660-RRATTR-021", "ISO9660-SUSP-016")  # directory and rockridge cases run here


def need(c, msg):
    if not c:
        raise AssertionError(msg)


def eq(got, want, what):
    need(got == want, f"{what}: got {str(got)[:160]} want {str(want)[:120]}")


class Img(isoparse.Iso):
    def __init__(self, path, start=0):
        h = open(path, "rb")
        self.b = mmap.mmap(h.fileno(), 0, access=mmap.ACCESS_READ)
        self.start, self.vds, n = start, [], start + 16
        while self.b[n * 2048 + 1:n * 2048 + 6] == b"CD001":
            self.vds.append(n)
            if self.b[n * 2048] == 255:
                break
            n += 1
        need(self.vds, f"no descriptor at sector {start + 16}")
        self.pvd = next(n for n in self.vds if self.b[n * 2048] == 1) * 2048
        self.bs = struct.unpack_from("<H", self.b, self.pvd + 128)[0]

    def types(self):
        return [(self.b[n * 2048], self.b[n * 2048 + 6]) for n in self.vds]

    def joliet(self):
        for n in self.vds:
            o = n * 2048
            if self.b[o] == 2 and self.b[o + 6] == 1 and self.b[o + 88:o + 91] in (b"%/@", b"%/C", b"%/E"):
                return o
        raise AssertionError("no Joliet descriptor")

    def evd(self):
        o = self.vd(2, 2)
        need(o is not None, "no enhanced descriptor")
        return o

    def root(self, vd):
        return self.rec(vd + 156)

    def walk(self, vd, kind="plain"):
        """{path: record}; kind plain | joliet | rr. Records '.' and '..' are left out."""
        root = self.root(vd)
        skip = 0
        if kind == "rr":
            dot = self.dir(root.ext + root.xar, root.size)[0]
            eq([e[0] for e in self.susp(dot, 0)][:1], ["SP"], "SP first in root '.'")
        res, todo = {}, [("", root.ext + root.xar, root.size)]
        while todo:
            pp, ext, size = todo.pop(0)
            recs = self.dir(ext, size)
            eq([r.id for r in recs[:2]], [b"\0", b"\1"], f"'.' and '..' of {pp or '/'}")
            for r in recs[2:]:
                r.sue = self.susp(r, skip) if kind == "rr" else []
                if kind == "joliet":
                    name = r.id.decode("utf-16-be")
                elif kind == "rr":
                    nm = b"".join(bytes(self.b[o + 5:o + n]) for s, o, n, a in r.sue if s == "NM")
                    name = (nm or r.id).decode("utf-8", "surrogateescape")
                else:
                    name = r.id.decode("latin1")
                p = pp + "/" + name
                need(p not in res, f"two records {p!r}")
                res[p] = r
                if r.flags & 2:
                    todo.append((p, r.ext + r.xar, r.size))
        return res

    def files(self, vd, kind="plain", strip=False):
        """{path: content bytes, or None for a directory}."""
        out = {}
        for p, r in self.walk(vd, kind).items():
            if strip:
                p = re.sub(r"\.?;1$", "", p)
            out[p[1:]] = None if r.flags & 2 else self.data(r)
        return out

    def data(self, r):
        o = (r.ext + r.xar) * self.bs
        return bytes(self.b[o:o + r.size])

    def ptable(self, vd, little=True, opt=False):
        """[(id, ext, parent, xar, offset in table)], table offset in image, size."""
        size = le32(self.b, vd + 132)
        e = "<" if little else ">"
        loc = struct.unpack_from(e + "I", self.b, vd + (140 if little else 148) + (4 if opt else 0))[0]
        o, base, out = loc * self.bs, loc * self.bs, []
        while o < base + size:
            n = self.b[o]
            need(n, "zero length path table record")
            out.append((bytes(self.b[o + 8:o + 8 + n]), struct.unpack_from(e + "I", self.b, o + 2)[0],
                        struct.unpack_from(e + "H", self.b, o + 6)[0], self.b[o + 1], o - base))
            o += 8 + n + n % 2
        return out, base, size

    def field(self, o, off, n):
        return bytes(self.b[o + off:o + off + n])


# ---- field edits ------------------------------------------------------------------------------------------------------------
def place(i, s):
    m = re.search(r"of the (primary|first supplementary) descriptor$", s)
    vd = i.joliet_or_first() if (m and m.group(1) != "primary") else i.pvd
    if s == "system area":
        return 0
    if s == "volume descriptor set terminator":
        return next(n for n in i.vds if i.b[n * 2048] == 255) * 2048
    if s == "directory record of path /D/.. in the plain tree":
        d = i.walk(i.pvd)["/D"]
        return i.dir(d.ext, d.size)[1].o
    g = re.match(r"(system use entry PX|TF stamps) \(occurrence 1\) of path /a/b/\.\. in the rock-ridge tree$", s)
    if g:
        d = i.walk(i.pvd, "rr")["/a/b"]
        r = i.dir(d.ext, d.size)[1]
        r.sue = i.susp(r, 0)
        return i.ent(r, "PX")[1] if "PX" in g.group(1) else i.ent(r, "TF")[1] + 5
    if s == "system use entry CE (occurrence 1) of path /d/l":
        return i.ent(i.walk(i.pvd, "rr")["/d/l"], "CE")[1]
    if s == "primary descriptor":
        return i.pvd
    if s == "first supplementary descriptor":
        return next(n for n in i.vds if i.b[n * 2048] == 2) * 2048
    if s == "enhanced descriptor":
        return i.evd()
    g = re.match(r"volume descriptor (\d+)$", s)
    if g:
        return (16 + int(g.group(1))) * 2048
    if s.startswith("root directory record"):
        return vd + 156
    g = re.match(r"path table record (\d+) of the path table \((little|big)-endian\)", s)
    if g:
        t, base, _ = i.ptable(vd, g.group(2) == "little")
        return base + t[int(g.group(1)) - 1][4]
    g = re.match(r"path table \((optional )?(little|big)-endian\)", s)
    if g:
        e = "<" if g.group(2) == "little" else ">"
        return struct.unpack_from(e + "I", i.b, vd + (140 if e == "<" else 148) + (4 if g.group(1) else 0))[0] * i.bs
    tree = "joliet" if "joliet" in s else "rr" if "rock-ridge" in s else "plain"
    path = re.search(r"of path (\S+)(?: in .*tree.*)?$", s).group(1)
    v = i.joliet() if tree == "joliet" else i.pvd
    if path in ("/", "/."):
        root = i.root(v)
        if s.startswith("system use entry"):
            dot = i.dir(root.ext + root.xar, root.size)[0]
            dot.sue = i.susp(dot, 0)
            return i.ent(dot, s.split()[3])[1]
        r = root
    else:
        r = i.root(v)
        for part in path.strip("/").split("/"):     # reads only the parents, so a directory not yet written is fine
            enc = lambda x: x.decode("utf-16-be" if tree == "joliet" else "latin1")
            hit = [c for c in i.dir(r.ext + r.xar, r.size)[2:] if enc(c.id) in (part, part + ";1")]
            need(hit, f"no {path}")
            r = hit[0]
    if s.startswith("directory record identifier"):
        return r.o + 33
    if s.startswith("directory record"):
        return r.o
    if s.startswith("extent of"):
        return (r.ext + r.xar) * i.bs
    raise AssertionError("place? " + s)


Img.joliet_or_first = lambda s: next(n for n in s.vds if s.b[n * 2048] == 2) * 2048


def value(base, e):
    v = e["value"]
    if v.startswith("copy:"):
        g = re.search(r"sector (\d+)", v)
        if g:
            return base.field(int(g.group(1)) * 2048, 0, e["size"])
        g = re.search(r"extent of path (\S+)", v)
        return base.field(place(base, f"extent of path {g.group(1)}" + (" in tree joliet" if "joliet" in v else "")), 0, e["size"])
    if v == "00 fill":
        return bytes(e["size"])
    return isoparse.value(v, e["size"])


def apply(src, dst, edits, sequential):
    subprocess.run(["cp", "--sparse=always", src, dst], check=True)
    base = Img(src)
    with open(dst, "r+b") as h:
        for e in edits:
            v = value(base, e)
            eq(len(v), e["size"], "value size of " + e["field"])
            o = place(Img(dst) if sequential else base, e["structure"]) + e["offset"]
            h.seek(o)
            h.write(v)
            h.flush()


# ---- recipes: shell run in an empty directory; the image is img.iso (writer) or base.iso (edit base) --------------------------
W = "set -e\n"
def wr(p, s):
    return f"mkdir -p \"$(dirname '{p}')\"; printf '{s}' > '{p}'\n"
def xa(a, out="img.iso", tree="t"):
    return f"$X -no_rc -as mkisofs {a} -o {out} {tree}\n"
def mk(a, out="img.iso", tree="t"):
    return f"$M -quiet {a} -o {out} {tree}\n"
def n(ch, k, name):
    return f"head -c {k} /dev/zero | tr '\\0' '{ch}' > '{name}'\n"

HELLO = wr("t/HELLO.TXT", "hello\\n")
HSUB = HELLO + wr("t/SUB/A.TXT", "a\\n")
R = {}
def add(cid, k, script):
    R[(cid, k)] = script

BASE_H = HELLO + mk("", "base.iso")
for c in ("ISO9660-BLOCK-001", "ISO9660-VD-003", "ISO9660-VD-004", "ISO9660-VD-005", "ISO9660-VD-008", "ISO9660-VD-011", "ISO9660-VD-012", "ISO9660-VD-013"):
    add(c, 0, BASE_H)
t = (wr("t/a_very_long_file_name_that_is_well_over_thirty_one_characters.data", "long\\n") + wr("t/two..dots.lower.case.txt", "dots\\n")
     + wr("t/report;1", "semi\\n") + wr("t/trailing.", "dot\\n") + wr("t/Mixed.Dir/inner.txt", "in\\n"))
add("ISO9660-ENHANCED-001", 0, t + xa("--norock -iso-level 4"))
t = (wr("t/Readme.Txt", "r\\n") + wr("t/a_very_long_file_name_that_is_well_over_thirty_one_characters.data", "long\\n")
     + wr("t/two..dots.tar.gz", "z\\n") + wr("t/Sub/inner.file", "in\\n"))
add("ISO9660-ENHANCED-002", 0, t + mk("-iso-level 4"))
add("ISO9660-ENHANCED-003", 0, "mkdir t; F=$(printf 'f%.0s' $(seq 203)); D=$(printf 'd%.0s' $(seq 207)); printf 'file\\n' > t/$F.txt; mkdir t/$D; printf 'x\\n' > t/$D/x.txt\n" + xa("--norock -iso-level 4"))
t = wr("t/A.TXT", "alpha\\n") + wr("t/DIR/B.TXT", "beta\\n")
t = wr("t/README.TXT", "joliet version one!\\n") + "mkdir t/SUB; head -c 100 /dev/zero > t/SUB/DATA.BIN\n"
add("ISO9660-JNAME-001", 0, t + xa("-J --norock").replace("-as mkisofs", "-compliance only_iso_version_off -as mkisofs"))
t = wr("t/ab", "a\\n") + wr("t/REPORT.TXT", "report 10\\n")
t = wr("t/README", "readme\\n") + wr("t/NOTES.TXT", "notes 09\\n")
add("ISO9660-JNAME-002", 0, t + xa("-J --norock").replace("-as mkisofs", "-compliance only_iso_version_off:no_j_force_dots_off -as mkisofs"))
t = wr("t/dir./a.txt", "in dir.\\n") + wr("t/dir", "plain dir file\\n") + wr("t/name..", "two dots\\n") + wr("t/name", "no dots\\n")
add("ISO9660-JNAME-003", 0, t + xa("-J --norock")); add("ISO9660-JNAME-003", 1, t + mk("-J"))
NAMES8 = ["é.txt", "αβ.txt", "ж.txt", "一.txt", "Ā.txt", "⼀.txt", "Ļ.txt", "㬱.txt", "Į.txt", "Ŝ.txt"]
t = "mkdir t\n" + "".join(f"printf '%s\\n' '{x}' > 't/{x}'\n" for x in NAMES8)
add("ISO9660-JNAME-004", 0, t + xa("-J --norock -input-charset utf-8")); add("ISO9660-JNAME-004", 1, t + mk("-J -input-charset utf-8"))
add("ISO9660-JNAME-005", 0, wr("t/smile-😀.txt", "smile\\n") + wr("t/𠀋.txt", "cjk\\n") + xa("-J --norock -joliet-utf16 -input-charset utf-8"))
t = "mkdir t; N=$(printf 'N%.0s' $(seq 60)); D=$(printf 'd%.0s' $(seq 64)); printf 'limit\\n' > t/$N.data; mkdir t/$D; printf 'x\\n' > t/$D/x.txt\n"
add("ISO9660-JNAME-006", 0, t + xa("-J --norock").replace("-as mkisofs", "-compliance only_iso_version_off -as mkisofs"))
t = "L=$(printf 'L%.0s' $(seq 90)); M2=$(printf 'M%.0s' $(seq 99)); D=$(printf 'd%.0s' $(seq 100)); mkdir -p t/$D; printf 'long\\n' > t/$L.data; printf 'max\\n' > t/$M2.txt; printf 'x\\n' > t/$D/x.txt\n"
add("ISO9660-JNAME-007", 0, t + xa("-J -joliet-long --norock")); add("ISO9660-JNAME-007", 1, t + mk("-J -joliet-long"))
add("ISO9660-JNAME-008", 0, "N=$(printf '\\xd2\\xbb%.0s' $(seq 99)).txt; mkdir t; printf 'cjk\\n' > \"t/$N\"\n" + xa("-input-charset gbk -J -joliet-long --norock"))
DEEP = "/".join(f"directory-level-{i:02}" for i in range(1, 11))
t = wr(f"t/{DEEP}/deep-file.txt", "deep\\n")
add("ISO9660-JNAME-009", 0, t + xa("-J -joliet-long -D --norock")); add("ISO9660-JNAME-009", 1, t + mk("-J -D"))
t = wr("t/Read Me - Long Mixed Case Name.Text", "mixed\\n") + wr("t/Sub Directory/another_File.bin", "other\\n")
add("ISO9660-JOLIET-001", 0, t + xa("-J --norock")); add("ISO9660-JOLIET-001", 1, t + mk("-J"))
t = wr("t/Mixed Case Long Name.Text", "level\\n")
add("ISO9660-JOLIET-002", 0, t + mk("-J -ucs-level 1")); add("ISO9660-JOLIET-002", 1, t + mk("-J -ucs-level 2"))
t = "mkdir t; head -c 2048 /dev/zero > t/boot.img\n" + wr("t/Mixed Case Long Name.Text", "data\\n")
a = "-b boot.img -c boot.cat -no-emul-boot -boot-load-size 4"
add("ISO9660-JOLIET-003", 0, t + xa("-J --norock " + a)); add("ISO9660-JOLIET-003", 1, t + mk("-J " + a))
t = wr("t/A.TXT", "label\\n")
add("ISO9660-JOLIET-004", 0, t + xa("-J --norock -V 'Mixed Case Label 2001'"))
add("ISO9660-JOLIET-004", 1, t + xa("-J --norock -V 'Mixed Case Label 2001'", "base.iso"))
t = wr("t/ABC/x.txt", "x\\n") + "mkdir t/ABC/FGH t/DE\n"
add("ISO9660-PATHTABLE-001", 0, t + xa("--norock")); add("ISO9660-PATHTABLE-001", 1, t + mk(""))
t = "mkdir t; (cd t && seq -f 'D%07g' 0 199 | xargs mkdir)\n"
add("ISO9660-PATHTABLE-002", 0, t + xa("--norock")); add("ISO9660-PATHTABLE-002", 1, t + mk(""))
t = "mkdir t; (cd t && seq -f 'D%07g' 0 65535 | xargs mkdir && mkdir D0065535/SUB)\n"
add("ISO9660-PATHTABLE-003", 0, t + xa("--norock")); add("ISO9660-PATHTABLE-003", 1, t + mk("-no-limit-pathtables"))
add("ISO9660-PATHTABLE-004", 0, "mkdir -p t/SUB\n" + mk("", "base.iso"))
add("ISO9660-PATHTABLE-005", 0, "mkdir -p t/SUB; { head -c 2048 /dev/zero | tr '\\0' A; head -c 2048 /dev/zero | tr '\\0' B; } > t/SUB/F.TXT\ntouch -d '2001-06-15 12:00:00' t/SUB/F.TXT t/SUB t\n" + mk("", "base.iso"))
CAT = lambda first, sec, start: f"truncate -s $(({start}*2048)) {first}; cat {first} {sec} > "
t = ("mkdir -p t1/dir t2\n" + n("K", 5000, "t1/keep.txt") + n("A", 3000, "t1/same.txt") + n("G", 100, "t1/gone.txt") + n("F", 100, "t1/dir/f1.txt")
     + n("B", 4000, "t2/same.txt") + n("N", 200, "t2/new.txt"))
add("ISO9660-SESSION-001", 0, t + "$X -no_rc -as mkisofs -o s1.iso t1\n$X -no_rc -indev stdio:s1.iso -outdev stdio:add.iso -grow_blindly 1000 -rm /gone.txt /dir/f1.txt -- -map t2/same.txt /same.txt -map t2/new.txt /new.txt -commit\n"
    + CAT("s1.iso", "add.iso", 1000) + "img.iso\n")
t = "mkdir t1 t2\n" + n("K", 5000, "t1/keep.txt") + n("A", 3000, "t1/same.txt") + n("G", 100, "t1/gone.txt") + n("B", 4000, "t2/same.txt") + n("N", 200, "t2/new.txt")
add("ISO9660-SESSION-002", 0, t + "$X -no_rc -outdev stdio:img.iso -map t1 / -commit\n$X -no_rc -dev stdio:img.iso -rm /gone.txt -- -map t2/same.txt /same.txt -map t2/new.txt /new.txt -commit\n")
two = lambda o1, o2, start=1000, w="$X -no_rc -as mkisofs": (f"{w} {o1} -o s1.iso treeA\n{w} {o2} -M s1.iso -C 0,{start} -o add.iso treeB\n" + CAT("s1.iso", "add.iso", start) + "img.iso\n")
MQ = "$M -quiet"
t = "mkdir treeA treeB\n" + n("K", 5000, "treeA/keep.bin") + n("N", 200, "treeB/new.txt")
t = "mkdir treeA treeB\n" + n("A", 3000, "treeA/a.txt") + n("B", 3000, "treeB/b.txt")
t = "mkdir t1 t2 t3\n" + n("1", 100, "t1/one.txt") + n("A", 1000, "t1/chg.txt") + n("2", 200, "t2/two.txt") + n("B", 2000, "t2/chg.txt") + n("3", 300, "t3/three.txt") + n("C", 3000, "t3/chg.txt")
for k, w in enumerate(("$X -no_rc -as mkisofs", MQ)):
    add("ISO9660-SESSION-003", k, t + f"{w} -R -o s1.iso t1\n{w} -R -M s1.iso -C 0,1000 -o add2.iso t2\ntruncate -s $((1000*2048)) s1.iso; cat s1.iso add2.iso > s12.iso\n{w} -R -M s12.iso -C 1000,2000 -o add3.iso t3\ntruncate -s $((2000*2048)) s12.iso; cat s12.iso add3.iso > img.iso\n")
t = "mkdir treeA treeB\n" + n("A", 3000, "treeA/a.txt") + n("B", 3000, "treeB/b.txt")
add("ISO9660-SESSION-004", 0, t + two("", "", 11600)); add("ISO9660-SESSION-004", 1, t + two("-R", "-R", 11600, MQ))
t = "mkdir treeA treeB\n" + n("A", 1000, "'treeA/Long First Name.txt'").replace("''", "'") + n("B", 2000, "'treeB/Second File.txt'").replace("''", "'")
add("ISO9660-SESSION-005", 0, t + two("-J -R", "-R")); add("ISO9660-SESSION-005", 1, t + two("-R -J", "-R", w=MQ))
add("ISO9660-SESSION-005", 2, t + "$X -no_rc -as mkisofs -R -o s1.iso treeA\n$X -no_rc -indev stdio:s1.iso -outdev stdio:add.iso -grow_blindly 1000 -rockridge off -map 'treeB/Second File.txt' '/Second File.txt' -commit\n" + CAT("s1.iso", "add.iso", 1000) + "img.iso\n")
t = "mkdir treeA treeB\n" + n("X", 2048, "treeA/boot1.img") + n("Y", 4096, "treeB/boot2.img")
for k, w in enumerate(("$X -no_rc -as mkisofs", MQ)):
    add("ISO9660-SESSION-006", k, t + two("-R -b boot1.img -c boot.cat -no-emul-boot -boot-load-size 4", "-R -b boot2.img -c boot2.cat -no-emul-boot -boot-load-size 8", w=w))
A80 = "a" * 80 + ".txt"
t = (wr("t/Mixed Name.txt", "mixed\\n") + wr("t/" + A80, "long\\n") + "chmod 640 't/Mixed Name.txt'; chown 1000:1000 't/Mixed Name.txt'\nln -s 'Mixed Name.txt' t/link\n" + wr("t/sub/inner.txt", "inner\\n"))
add("ISO9660-TREE-001", 0, t + xa("-J -iso-level 4")); add("ISO9660-TREE-001", 1, t + mk("-R -J"))
two_ = wr("t/Mixed Name.txt", "mixed\\n") + wr("t/" + A80, "long\\n")
add("ISO9660-TREE-002", 0, two_ + mk("-iso-level 4 -J")); add("ISO9660-TREE-002", 1, two_ + xa("--norock -J -iso-level 4"))
t = wr("t/lower_case_long_name.txt", "long\\n") + wr("t/sub/inner.txt", "inner\\n")
add("ISO9660-TREE-003", 0, t + mk("-J", "base.iso")); add("ISO9660-TREE-003", 1, t + mk("-J", "base.iso"))
add("ISO9660-TREE-004", 0, two_ + mk("-iso-level 4 -J", "base.iso")); add("ISO9660-TREE-004", 1, two_ + mk("-iso-level 4 -J", "base.iso"))
add("ISO9660-TREE-005", 0, two_ + mk("-R -J", "base.iso"))
t = "".join(wr("t/" + p, p.split("/")[-1] + "\\n") for p in ("both.txt", "onlyjoliet.txt", "onlyplain.txt", "jolietdir/j.txt", "plaindir/p.txt"))
a = "-J -hide onlyjoliet.txt -hide jolietdir -hide-joliet onlyplain.txt -hide-joliet plaindir"
add("ISO9660-TREE-006", 0, t + xa("--norock " + a)); add("ISO9660-TREE-006", 1, t + mk(a))
t = wr("t/a.txt", "a\\n") + wr("t/b.txt", "b\\n") + wr("t/sub/c.txt", "c\\n")
add("ISO9660-TREE-007", 0, t + mk("-R -J -hide a.txt -hide b.txt -hide sub")); add("ISO9660-TREE-007", 1, t + xa("-J -hide a.txt -hide b.txt -hide sub"))
add("ISO9660-TREE-008", 0, two_ + mk("-R -J", "base.iso"))
t = HSUB
add("ISO9660-VD-001", 0, t + xa("--norock")); add("ISO9660-VD-001", 1, t + mk(""))
add("ISO9660-VD-002", 0, HELLO + xa("--norock -partition_offset 16"))
add("ISO9660-VD-006", 0, HELLO + 'rep(){ printf "$1%.0s" $(seq $2); }\n' + xa('--norock -V "$(rep V 32)" -volset "$(rep S 128)" -publisher "$(rep P 128)" -preparer "" -sysid SYS1 -copyright "$(rep C 33).TXT" -abstract "$(rep A 33).TXT" -biblio "$(rep B 33).TXT"'))
add("ISO9660-VD-007", 0, HELLO + mk("-V \"$(printf 'My disc \\303\\251')\""))
add("ISO9660-VD-009", 0, HELLO + "head -c 65536 /dev/zero | tr '\\0' Z > p.img\n" + xa("--norock -append_partition 2 0x83 p.img"))
add("ISO9660-VD-009", 1, HELLO + mk("") + "truncate -s +1048576 img.iso\n")
BIG = "mkdir -p t/SUB; for i in 1 2 3; do truncate -s 1610612736 t/A$i.BIN; done; printf 'high\\n' > t/Z.TXT; printf 'sub\\n' > t/SUB/F.TXT\n"
add("ISO9660-VD-010", 0, BIG + mk("")); add("ISO9660-VD-010", 1, BIG + mk("", "base.iso"))
add("ISO9660-VD-014", 0, HELLO + "TZ=UTC " + mk("-creation-date '2001-06-15 12:00:00.00+0530' -modification-date '2001-06-16 13:00:00.00-0800'"))

# ---- checks -----------------------------------------------------------------------------------------------------------------
C = {}
def chk(cid):
    def d(f):
        C[cid] = f
        return f
    return d
def plain(i):
    return i.files(i.pvd, strip=True)
def jol(i):
    return i.files(i.joliet(), "joliet")
def nover(d):
    return {re.sub(r";1$", "", k): v for k, v in d.items()}
def hello(i):
    eq(plain(i), {"HELLO.TXT": b"hello\n"}, "root")
def size(p):
    return os.path.getsize(p)
T = [(1, 1), (255, 1)]

def block(i, bs, vss, lpt, mpt, root, hel):
    eq((i.bs, le32(i.b, i.pvd + 80)), (bs, vss), "block size, volume space")
    eq(i.files(i.pvd, strip=True), {"HELLO.TXT": b"hello\n"}, "root")
    eq((le32(i.b, i.pvd + 140), struct.unpack_from(">I", i.b, i.pvd + 148)[0]), (lpt, mpt), "path table locations")
    for l in (True, False):
        eq([x[1] for x in i.ptable(i.pvd, l)[0]], [root], "path table root")
    eq((i.root(i.pvd).ext, i.walk(i.pvd)["/HELLO.TXT;1"].ext), (root, hel), "root and file blocks")
    eq(len(i.b), 358400, "image size")
def b2(i, k, p):
    block(i, 512, 700, 76, 84, 92, 97)
    eq(i.field(0, 24 * 2048, 6), bytes(6), "old data cleared")
C["ISO9660-BLOCK-001"] = b2

@chk("ISO9660-ENHANCED-001")
def _(i, k, p):
    eq(i.types(), [(1, 1), (2, 2), (255, 1)], "descriptors")
    e = i.evd()
    eq((i.field(e, 88, 32), i.b[e + 881]), (bytes(32), 2), "escapes, fsv")
    need(i.root(e).ext != i.root(i.pvd).ext, "enhanced tree not own")
    eq(i.files(e), {"a_very_long_file_name_that_is_well_over_thirty_one_characters.data": b"long\n", "two..dots.lower.case.txt": b"dots\n",
                    "report;1": b"semi\n", "trailing.": b"dot\n", "Mixed.Dir": None, "Mixed.Dir/inner.txt": b"in\n"}, "enhanced tree")

@chk("ISO9660-ENHANCED-002")
def _(i, k, p):
    eq(i.types(), [(1, 1), (2, 2), (255, 1)], "descriptors")
    e = i.evd()
    a, b = bytearray(i.field(i.pvd, 0, 2048)), i.field(e, 0, 2048)
    a[0], a[6], a[881] = 2, 2, 2
    eq([x for x in range(2048) if a[x] != b[x]], [], "bytes differing from the primary copy")
    eq(i.files(e), {"Readme.Txt": b"r\n", "a_very_long_file_name_that_is_well_over_thirty_one_characters.data": b"long\n",
                    "two..dots.tar.gz": b"z\n", "Sub": None, "Sub/inner.file": b"in\n"}, "tree")

@chk("ISO9660-ENHANCED-003")
def _(i, k, p):
    eq(i.files(i.evd()), {"f" * 203 + ".txt": b"file\n", "d" * 207: None, "d" * 207 + "/x.txt": b"x\n"}, "enhanced tree")

def lens(i, path, fi, dr):
    r = i.walk(i.joliet(), "joliet")["/" + path]
    eq((r.fi, r.len), (fi, dr), f"LEN_FI, LEN_DR of {path[:12]}")
@chk("ISO9660-JNAME-001")
def _(i, k, p):
    eq(jol(i), {"README.TXT;1": b"joliet version one!\n", "SUB": None, "SUB/DATA.BIN;1": bytes(100)}, "joliet")
    lens(i, "README.TXT;1", 24, 58)
@chk("ISO9660-JNAME-002")
def _(i, k, p):
    eq(jol(i), {"README.;1": b"readme\n", "NOTES.TXT;1": b"notes 09\n"}, "joliet")
    eq(i.walk(i.joliet(), "joliet")["/README.;1"].fi, 18, "LEN_FI")
C["ISO9660-JNAME-003"] = lambda i, k, p: eq(jol(i), {"dir.": None, "dir./a.txt": b"in dir.\n", "dir": b"plain dir file\n", "name..": b"two dots\n", "name": b"no dots\n"}, "joliet")
@chk("ISO9660-JNAME-004")
def _(i, k, p):
    eq(jol(i), {x: (x + "\n").encode() for x in NAMES8}, "joliet")
    eq([i.walk(i.joliet(), "joliet")["/" + x].fi for x in NAMES8], [12 if x == "αβ.txt" else 10 for x in NAMES8], "LEN_FI")
@chk("ISO9660-JNAME-005")
def _(i, k, p):
    eq(jol(i), {"smile-😀.txt": b"smile\n", "𠀋.txt": b"cjk\n"}, "joliet")
    a, b = i.walk(i.joliet(), "joliet")["/smile-😀.txt"], i.walk(i.joliet(), "joliet")["/𠀋.txt"]
    eq((a.fi, b.fi), (24, 12), "LEN_FI")
    need(b"\xd8\x3d\xde\x00" in a.id and b"\xd8\x40\xdc\x0b" in b.id, "surrogate pairs")
@chk("ISO9660-JNAME-006")
def _(i, k, p):
    N, D = "N" * 60 + ".data;1", "d" * 64
    eq(jol(i), {N: b"limit\n", D: None, D + "/x.txt;1": b"x\n"}, "joliet")
    lens(i, N, 134, 168), lens(i, D, 128, 162)
@chk("ISO9660-JNAME-007")
def _(i, k, p):
    L, M_, D = "L" * 90 + ".data", "M" * 99 + ".txt", "d" * 100
    eq(jol(i), {L: b"long\n", M_: b"max\n", D: None, D + "/x.txt": b"x\n"}, "joliet")
    lens(i, L, 190, 224), lens(i, M_, 206, 240), lens(i, D, 200, 234)
@chk("ISO9660-JNAME-008")
def _(i, k, p):
    N = "一" * 99 + ".txt"
    eq(jol(i), {N: b"cjk\n"}, "joliet")
    eq(len(N.encode()), 301, "utf-8 length")
    lens(i, N, 206, 240)
@chk("ISO9660-JNAME-009")
def _(i, k, p):
    d = DEEP.split("/")
    want = {"/".join(d[:j]): None for j in range(1, 11)}
    want[DEEP + "/deep-file.txt"] = b"deep\n"
    eq(nover(jol(i)), want, "joliet")

@chk("ISO9660-JOLIET-001")
def _(i, k, p):
    j = i.joliet()
    eq(i.field(j, 88, 3), b"%/E", "escape")
    need(i.root(j).ext != i.root(i.pvd).ext and i.ptable(j)[1] != i.ptable(i.pvd)[1], "own root and path table")
    eq(i.files(j, "joliet"), {"Read Me - Long Mixed Case Name.Text": b"mixed\n", "Sub Directory": None, "Sub Directory/another_File.bin": b"other\n"}, "joliet")
    dot = i.dir(i.root(i.pvd).ext, i.root(i.pvd).size)[0]
    need(dot.len == 34 or i.field(dot.su, 0, 2) != b"SP", "primary has SP")
@chk("ISO9660-JOLIET-002")
def _(i, k, p):
    eq(i.field(i.joliet(), 88, 3), [b"%/@", b"%/C"][k], "escape")
    eq(jol(i), {"Mixed Case Long Name.Text": b"level\n"}, "joliet")

def boot(i, sector, count, size_, path, tree, kind="plain", fill=None):
    o = sector * 2048
    eq((i.b[o], i.field(o, 7, 23)), (0, b"EL TORITO SPECIFICATION"), f"boot record at {sector}")
    c = le32(i.b, o + 71) * i.bs
    eq((i.b[c], i.b[c + 1], i.field(c, 30, 2)), (1, 0, b"\x55\xaa"), "validation entry, platform 0")
    e = i.field(c, 32, 32)
    r = i.walk(tree, kind)[path]
    eq((e[0], e[1], struct.unpack_from("<H", e, 2)[0], struct.unpack_from("<H", e, 6)[0], le32(e, 8), r.size),
       (0x88, 0, 0, count, r.ext, size_), "default entry: indicator, media, segment, count, RBA, image size")
    if fill:
        eq(i.data(r), fill * size_, "image bytes")
    return r

@chk("ISO9660-JOLIET-003")
def _(i, k, p):
    eq([t for t, v in i.types()], [1, 0, 2, 255], "descriptor types")
    f = jol(i)
    eq(sorted(f), ["Mixed Case Long Name.Text", "boot.cat", "boot.img"], "joliet names")
    eq((f["Mixed Case Long Name.Text"], f["boot.img"][8:64], len(f["boot.img"])), (b"data\n", bytes(56), 2048), "contents")
    boot(i, 17, 4, 2048, "/boot.img", i.joliet(), "joliet")
@chk("ISO9660-JOLIET-004")
def _(i, k, p):
    want = ["Mixed Case Label".encode("utf-16-be"), ("Short Joliet" + " " * 4).encode("utf-16-be")][k]
    eq(i.field(i.joliet(), 40, 32), want, "joliet volume identifier")
    eq(i.field(i.pvd, 40, 32).rstrip().upper().replace(b"_", b" "), b"MIXED CASE LABEL 2001", "primary identifier")
    eq(nover(jol(i)), {"A.TXT": b"label\n"}, "files")

@chk("ISO9660-PATHTABLE-001")
def _(i, k, p):
    want = [(b"\0", 1), (b"ABC", 1), (b"DE", 1), (b"FGH", 2)]
    for l in (True, False):
        t, _b, s = i.ptable(i.pvd, l)
        eq(([(x[0], x[2]) for x in t], s, [x[4] for x in t]), (want, 44, [0, 10, 22, 32]), "path table")
    eq(plain(i), {"ABC": None, "DE": None, "ABC/FGH": None, "ABC/X.TXT": b"x\n"}, "tree")
@chk("ISO9660-PATHTABLE-002")
def _(i, k, p):
    eq(plain(i), {f"D{j:07}": None for j in range(200)}, "root")
    for l in (True, False):
        t, base, s = i.ptable(i.pvd, l)
        eq(s, 3210, "path table size")
        eq((t[128][0], t[128][4], t[129][4]), (b"D0000127", 2042, 2058), "record across the boundary")
@chk("ISO9660-PATHTABLE-003")
def _(i, k, p):
    f = i.walk(i.pvd)
    eq((len(f), "/D0065535/SUB" in f, sum(1 for x in f if x.count("/") == 1)), (65537, True, 65536), "tree")
    for l in (True, False):
        t = i.ptable(i.pvd, l)[0]
        eq((len(t), t[65537][0], t[65537][2], t[65536][0]), (65538, b"SUB", 1, b"D0065535"), "record 65538")
@chk("ISO9660-PATHTABLE-004")
def _(i, k, p):
    eq((le32(i.b, i.pvd + 144), struct.unpack_from(">I", i.b, i.pvd + 152)[0]), (20, 22), "optional locations")
    for l in (True, False):
        a, b = i.ptable(i.pvd, l), i.ptable(i.pvd, l, True)
        eq((a[0], a[2]), (b[0], 22), "optional copy")
    eq(plain(i), {"SUB": None}, "root")
@chk("ISO9660-PATHTABLE-005")
def _(i, k, p):
    s = i.walk(i.pvd)["/SUB"]
    eq((s.ext, s.xar), (24, 1), "SUB extent, xar")
    f = i.walk(i.pvd)["/SUB/F.TXT;1"]
    eq((f.ext, i.data(f)), (26, b"B" * 2048), "F.TXT")
    for l in (True, False):
        t = i.ptable(i.pvd, l)[0]
        eq((t[1][0], t[1][1], t[1][3]), (b"SUB", 24, 1), "path table record 2")
    eq(i.field(24 * 2048, 8, 2), b"\xaa\xaa", "XAR at block 24")

def B(c, k):
    return c.encode() * k
def sess(p, start):
    i = Img(p, start)
    return i, i.walk(i.pvd)
@chk("ISO9660-SESSION-001")
def _(i, k, p):
    s, w = sess(p, 1000)
    eq(plain(s), {"KEEP.TXT": B("K", 5000), "SAME.TXT": B("B", 4000), "NEW.TXT": B("N", 200), "DIR": None} if "KEEP.TXT" in plain(s) else
       {"keep.txt": B("K", 5000), "same.txt": B("B", 4000), "new.txt": B("N", 200), "dir": None}, "session 2 tree")
    old = plain(Img(p))
    need(len(old) == 5, f"sector 16 is not session 1: {list(old)}")
    need(w.get("/KEEP.TXT;1", w.get("/keep.txt")).ext < 1000, "keep.txt not in session 1")
@chk("ISO9660-SESSION-002")
def _(i, k, p):
    f = {x.upper(): v for x, v in plain(i).items()}
    eq(f, {"KEEP.TXT": B("K", 5000), "SAME.TXT": B("B", 4000), "NEW.TXT": B("N", 200)}, "sector 16 tree")
    new = Img(p, 64)
    eq(le32(i.b, i.pvd + 80), 64 + le32(new.b, new.pvd + 80), "sector 16 volume space counts from block 0 to the newest session's end")
    eq(i.root(i.pvd).ext, new.root(new.pvd).ext, "same absolute root as the newest session's own descriptors")
    NOTE.append(f"newest session at block 64, volume space {le32(i.b, i.pvd + 80)}, image {len(i.b) // 2048} blocks")
    old = {x.upper(): v for x, v in plain(Img(p, 32)).items()}
    eq(sorted(old), ["GONE.TXT", "KEEP.TXT", "SAME.TXT"], "descriptors at sector 48")
@chk("ISO9660-SESSION-003")
def _(i, k, p):
    s, w = sess(p, 2000)
    eq({x.upper(): v for x, v in plain(s).items()}, {"ONE.TXT": B("1", 100), "TWO.TXT": B("2", 200), "THREE.TXT": B("3", 300), "CHG.TXT": B("C", 3000)}, "session 3 tree")
    w = {x.upper(): r.ext for x, r in w.items()}
    need(w["/ONE.TXT;1"] < 1000 <= w["/TWO.TXT;1"] < 2000 <= w["/THREE.TXT;1"], f"extents {w}")
    Img(p, 1000)
@chk("ISO9660-SESSION-004")
def _(i, k, p):
    s, w = sess(p, 11600)
    eq({x.upper(): v for x, v in plain(s).items()}, {"A.TXT": B("A", 3000), "B.TXT": B("B", 3000)}, "session 2 tree")
    v1 = le32(i.b, i.pvd + 80)
    need(v1 < 11600, "session 1 too large")
    eq(i.b[v1 * 2048:11600 * 2048].count(0), (11600 - v1) * 2048, "gap zero")
@chk("ISO9660-SESSION-005")
def _(i, k, p):
    s = Img(p, 1000)
    eq([t for t, v in s.types()], [1, 255], "session 2 descriptors")
    want = {"Long First Name.txt": B("A", 1000), "Second File.txt": B("B", 2000)}
    if k < 2:
        eq(s.files(s.pvd, "rr"), want, "rock ridge tree")
        eq(sorted(i.files(i.joliet(), "joliet")), ["Long First Name.txt"], "session 1 joliet")
    else:
        root = s.root(s.pvd)
        dot = s.dir(root.ext, root.size)[0]
        need(dot.len == 34 or s.field(dot.su, 0, 2) != b"SP", "session 2 still has Rock Ridge")
        f = s.files(s.pvd)
        eq(sorted(f.values()), sorted(want.values()), f"contents of {sorted(f)}")
        NOTE.append("plain names: " + ", ".join(sorted(f)))
@chk("ISO9660-SESSION-006")
def _(i, k, p):
    s = Img(p, 1000)
    eq([t for t, v in s.types()], [1, 0, 255], "session 2 descriptors")
    eq(Img(p).types()[1][0], 0, "session 1 boot record")
    f = s.files(s.pvd, "rr")
    NOTE.append("listed: " + ", ".join(sorted(f)))
    want = {"boot1.img", "boot2.img", "boot2.cat"} | ({"boot.cat"} if k == 1 else set())
    need(want <= set(f) and (set(f) - want) <= ({"boot.cat"} if k == 0 else set()), f"listing {sorted(f)}")
    r = boot(s, 1017, 8, 4096, "/boot2.img", s.pvd, "rr", b"Y")
    need(r.ext > 1000, "RBA")

def px(i, r):
    o = i.ent(r, "PX")[1]
    return le32(i.b, o + 4), le32(i.b, o + 20), le32(i.b, o + 28)
@chk("ISO9660-TREE-001")
def _(i, k, p):
    need((2, 1) in i.types() and ((2, 2) in i.types()) == (k == 0), f"descriptors {i.types()}")
    f = i.files(i.pvd, "rr")
    eq(f, {"Mixed Name.txt": b"mixed\n", A80: b"long\n", "link": b"", "sub": None, "sub/inner.txt": b"inner\n"}, "rock ridge tree")
    w = i.walk(i.pvd, "rr")
    eq(px(i, w["/Mixed Name.txt"]), (0o100640, 1000, 1000), "PX")
    eq((px(i, w["/link"])[0] >> 12, i.target(w["/link"])), (10, b"Mixed Name.txt"), "symlink")
    for vd, kind in [(i.joliet(), "joliet")] + ([(i.evd(), "plain")] if k == 0 else []):
        root = i.root(vd)
        dot = i.dir(root.ext, root.size)[0]
        need(dot.len == 34 or i.field(dot.su, 0, 2) != b"SP", "SUSP in " + kind)
def nosp(i):
    root = i.root(i.pvd)
    dot = i.dir(root.ext, root.size)[0]
    need(dot.len == 34 or i.field(dot.su, 0, 2) != b"SP", "Rock Ridge present")
@chk("ISO9660-TREE-002")
def _(i, k, p):
    eq(i.types(), [[(1, 1), (2, 2), (2, 1), (255, 1)], [(1, 1), (2, 1), (2, 2), (255, 1)]][k], "descriptor order")
    nosp(i)
    eq(nover(jol(i)), {"Mixed Name.txt": b"mixed\n", ["a" * 64, "a" * 61 + ".txt"][k]: b"long\n"}, "joliet")
@chk("ISO9660-TREE-003")
def _(i, k, p):
    eq(i.types(), [(1, 1), (2, 1), (255, 1)], "descriptors")
    o = i.vd(2, 1)
    eq(i.field(o, 88, 32), [bytes(32), b"%/G".ljust(32, b"\0")][k], "escapes")
    eq(plain(i), {"LOWER_CA.TXT": b"long\n", "SUB": None, "SUB/INNER.TXT": b"inner\n"}, "primary")
    need(i.root(o).ext != i.root(i.pvd).ext, "own tree")
@chk("ISO9660-TREE-004")
def _(i, k, p):
    eq(i.types(), [(1, 1), (2, 1), (2, 1), (255, 1)], "descriptors")
    o = i.vds[1] * 2048
    eq((i.field(o, 88, 32), i.b[o + 881]), ([bytes(32), b"%/G".ljust(32, b"\0")][k], 1), "first supplementary")
    nosp(i)
    eq(nover(jol(i)), {"Mixed Name.txt": b"mixed\n", "a" * 64: b"long\n"}, "joliet")
@chk("ISO9660-TREE-005")
def _(i, k, p):
    root = i.root(i.pvd)
    dot = i.dir(root.ext, root.size)[0]
    s = i.susp(dot, 0)
    er = [e for e in s if e[0] == "ER"]
    eq((s[0][0], len(er), i.field(er[0][1], 8, 10)), ("SP", 1, b"OTHER_1991"), "SP and ER")
    eq(nover(jol(i)), {"Mixed Name.txt": b"mixed\n", "a" * 64: b"long\n"}, "joliet")
@chk("ISO9660-TREE-006")
def _(i, k, p):
    nosp(i)
    eq(nover(jol(i)), {"both.txt": b"both.txt\n", "onlyjoliet.txt": b"onlyjoliet.txt\n", "jolietdir": None, "jolietdir/j.txt": b"j.txt\n"}, "joliet")
    f = plain(i)
    eq(sorted(v for v in f.values() if v), [b"both.txt\n", b"onlyplain.txt\n", b"p.txt\n"], f"primary {sorted(f)}")
    eq(len(f), 4, f"primary {sorted(f)}")
@chk("ISO9660-TREE-007")
def _(i, k, p):
    eq(i.files(i.pvd, "rr"), {}, "rock ridge tree")
    eq(nover(jol(i)), {"a.txt": b"a\n", "b.txt": b"b\n", "sub": None, "sub/c.txt": b"c\n"}, "joliet")
@chk("ISO9660-TREE-008")
def _(i, k, p):
    j = i.joliet()
    eq(i.root(j).ext, 8, "joliet root block")
    need(i.root(i.pvd).ext > 8, "primary root")
    eq(i.files(i.pvd, "rr"), {"Mixed Name.txt": b"mixed\n", A80: b"long\n"}, "rock ridge")
    eq(nover(jol(i)), {"Mixed Name.txt": b"mixed\n", "a" * 64: b"long\n"}, "joliet after the move")
    for l in (True, False):
        eq(i.ptable(j, l)[0][0][1], 8, "joliet path table root")
    eq(i.dir(8, 2048)[0].ext, 8, "'.'")
    eq(i.dir(8, 2048)[1].ext, 8, "'..'")

@chk("ISO9660-VD-001")
def _(i, k, p):
    eq((i.types(), i.vds[0], i.bs), (T, 16, 2048), "descriptors")
    eq(plain(i), {"HELLO.TXT": b"hello\n", "SUB": None, "SUB/A.TXT": b"a\n"}, "tree")
@chk("ISO9660-VD-002")
def _(i, k, p):
    hello(i)
    eq(i.field(0, 510, 2), b"\x55\xaa", "MBR signature")
    part = p + ".part"
    open(part, "wb").write(i.b[16 * 2048:])          # the partition: its LBAs count from block 16
    q = Img(part, 0)
    eq((q.types(), q.vds[0]), (T, 16), "second set at block 32 of the disc")
    eq(plain(q), {"HELLO.TXT": b"hello\n"}, "partition tree with LBAs reduced by 16")
    NOTE.append(f"root block {i.root(i.pvd).ext} of the disc set, {q.root(q.pvd).ext} + 16 of the partition set")
    os.unlink(part)
def seq(i, want):
    eq([t for t, v in i.types()], want, "descriptor types")
    eq(i.vds, list(range(16, 16 + len(want))), "sectors")
    hello(i)
C["ISO9660-VD-003"] = lambda i, k, p: seq(i, [0, 1, 255])
@chk("ISO9660-VD-004")
def _(i, k, p):
    seq(i, [1, 3, 255])
    o = 17 * 2048
    eq((i.b[o + 6], i.field(o, 40, 32), le32(i.b, o + 72), le32(i.b, o + 80)), (1, b"CORPUSPART".ljust(32), 32, 8), "partition descriptor")
    need(32 + 8 <= le32(i.b, i.pvd + 80), "inside")
@chk("ISO9660-VD-005")
def _(i, k, p):
    seq(i, [1, 1, 255])
    eq(i.field(16 * 2048, 0, 2048), i.field(17 * 2048, 0, 2048), "copies")
@chk("ISO9660-VD-006")
def _(i, k, p):
    hello(i)
    got = [i.field(i.pvd, o, n_) for o, n_ in ((40, 32), (190, 128), (318, 128), (8, 32), (446, 128), (574, 128), (702, 37), (739, 37), (776, 37))]
    want = [b"V" * 32, b"S" * 128, b"P" * 128, b"SYS1".ljust(32), b" " * 128, b" " * 128] + [(c * 33 + ".TXT").encode() for c in "CAB"]
    bad = [(j, got[j].strip()[:40]) for j in range(9) if got[j] != want[j]]
    eq(bad, [], "identifier fields (volid,volset,publisher,sysid,preparer,application,copyright,abstract,biblio)")
@chk("ISO9660-VD-007")
def _(i, k, p):
    hello(i)
    eq(i.field(i.pvd, 40, 32), b"My disc \xc3\xa9".ljust(32), "volume identifier")
@chk("ISO9660-VD-008")
def _(i, k, p):
    hello(i)
    eq([i.field(i.pvd, o, 17) for o in (813, 830, 847, 864)], [b"0" * 16 + b"\0"] * 4, "dates")
@chk("ISO9660-VD-009")
def _(i, k, p):
    hello(i)
    end = le32(i.b, i.pvd + 80) * 2048
    need(len(i.b) > end, "image not longer than the volume")
    if k == 0:
        need(i.b.find(b"Z" * 65536, end) >= 0, "partition bytes not after the volume space")
        eq(i.field(0, 510, 2), b"\x55\xaa", "MBR")
@chk("ISO9660-VD-010")
def _(i, k, p):
    w = i.walk(i.pvd)
    eq(sorted(w), ["/A1.BIN;1", "/A2.BIN;1", "/A3.BIN;1", "/SUB", "/SUB/F.TXT;1", "/Z.TXT;1"], "tree")
    eq([w[f"/A{j}.BIN;1"].size for j in (1, 2, 3)], [1610612736] * 3, "A sizes")
    eq((i.data(w["/Z.TXT;1"]), i.data(w["/SUB/F.TXT;1"])), (b"high\n", b"sub\n"), "contents")
    need(w["/Z.TXT;1"].ext >= 0x200000, "Z.TXT below 4 GiB")
    if k == 1:
        a3 = w["/A3.BIN;1"]
        eq(w["/SUB"].ext, 2300000, "SUB extent")
        need(a3.ext <= 2300000 < a3.ext + a3.size // 2048, "not inside A3")
        for l in (True, False):
            eq(i.ptable(i.pvd, l)[0][1][1], 2300000, "path table")
C["ISO9660-VD-011"] = lambda i, k, p: (eq(i.b[i.pvd + 882], 0x20, "byte 882"), hello(i))
C["ISO9660-VD-012"] = lambda i, k, p: (eq([i.field(n * 2048, 0, 7) for n in (16, 17, 18)], [b"\x01CD001\x01", b"\xffCD001\x01", b"\xffCD001\x01"], "sectors 16-18"), hello(i))
C["ISO9660-VD-013"] = lambda i, k, p: seq(i, [1] + [0] * 7 + [255])
@chk("ISO9660-VD-014")
def _(i, k, p):
    hello(i)
    eq(i.field(i.pvd, 813, 17), b"2001061512000000\x16", "creation")
    eq(i.field(i.pvd, 830, 17), b"2001061613000000\xe0", "modification")

SCR, NOTE = "", []

# ---- cases added after the first run ----------------------------------------------------------------------------------------
R[("ISO9660-ENHANCED-004", 1)] = R[("ISO9660-ENHANCED-001", 0)].replace("-o img.iso", "-o base.iso")
for c in ("ISO9660-VD-015", "ISO9660-VD-016"):
    R[(c, 1)] = R[("ISO9660-VD-001", 0)].replace("-o img.iso", "-o base.iso")
R[("ISO9660-TREE-009", 0)] = R[("ISO9660-TREE-001", 0)].split("$X")[0] + xa("-J", "base.iso")
add("ISO9660-DIR-011", 1, wr("t/D/F.TXT", "f\\n") + wr("t/R.TXT", "r\\n") + mk("-no-pad", "base.iso"))
add("ISO9660-RRATTR-021", 1, "mkdir -p t/a/b; printf 'x\\n' > t/a/b/f.txt; chown 0:0 t; chmod 0755 t; chown 1000:100 t/a; chmod 0750 t/a; chown 2000:2000 t/a/b; chmod 0700 t/a/b; "
    "touch -d '2001-01-01 00:00:00 UTC' t; touch -d '2002-02-02 00:00:00 UTC' t/a; touch -d '2003-03-03 00:00:00 UTC' t/a/b\n" + xa("-R", "base.iso"))
add("ISO9660-SUSP-016", 1, "mkdir -p t/d; ln -s $(printf 'a%.0s' $(seq 200)) t/d/l\n$X -no_rc -outdev base.iso -rockridge on -map t /\n")

@chk("ISO9660-ENHANCED-004")
def _(i, k, p):
    eq(i.types(), [(1, 1), (2, 2), (255, 1)], "descriptors")
    e = i.evd()
    eq(i.b[e + 881], 1, "file structure version")
    eq(i.files(e), {"a_very_long_file_name_that_is_well_over_thirty_one_characters.data": b"long\n", "two..dots.lower.case.txt": b"dots\n",
                    "report;1": b"semi\n", "trailing.": b"dot\n", "Mixed.Dir": None, "Mixed.Dir/inner.txt": b"in\n"}, "enhanced tree")

def sub_tree(i):
    eq(plain(i), {"HELLO.TXT": b"hello\n", "SUB": None, "SUB/A.TXT": b"a\n"}, "tree")
@chk("ISO9660-VD-015")
def _(i, k, p):
    eq([i.field(i.pvd, o, 17) for o in (847, 864)], [bytes(17)] * 2, "expiration, effective")
    sub_tree(i)
@chk("ISO9660-VD-016")
def _(i, k, p):
    t = place(i, "volume descriptor set terminator")
    eq((i.field(t, 0, 7), i.field(t, 7, 16), i.b[t + 2047]), (b"\xffCD001\x01", b"\xa5" * 16, 0xa5), "terminator")
    sub_tree(i)
@chk("ISO9660-TREE-009")
def _(i, k, p):
    eq(i.types(), [(2, 1), (1, 1), (255, 1)], "descriptor order")
    eq(i.files(i.pvd, "rr"), {"Mixed Name.txt": b"mixed\n", A80: b"long\n", "link": b"", "sub": None, "sub/inner.txt": b"inner\n"}, "rock ridge tree")
    w = i.walk(i.pvd, "rr")
    eq(px(i, w["/Mixed Name.txt"]), (0o100640, 1000, 1000), "PX")
    eq((px(i, w["/link"])[0] >> 12, i.target(w["/link"])), (10, b"Mixed Name.txt"), "symlink")
@chk("ISO9660-DIR-011")
def _(i, k, p):
    eq(plain(i), {"D": None, "D/F.TXT": b"f\n", "R.TXT": b"r\n"}, "tree")
    d = i.walk(i.pvd)["/D"]
    eq((i.root(i.pvd).ext, d.ext, d.size), (23, 24, 2048), "layout")
    eq(i.dir(d.ext, d.size)[1].ext, 24, "'..' of D")
@chk("ISO9660-RRATTR-021")
def _(i, k, p):
    w = i.walk(i.pvd, "rr")
    eq(sorted(w), ["/a", "/a/b", "/a/b/f.txt"], "tree")
    eq((px(i, w["/a"]), px(i, w["/a/b"])), ((0o40750, 1000, 100), (0o40700, 2000, 2000)), "own records")
    b = w["/a/b"]
    dd = i.dir(b.ext, b.size)[1]
    dd.sue = i.susp(dd, 0)
    tf = i.ent(dd, "TF")[1]
    NOTE.append(f"TF flags {i.b[tf + 4]:#x}")
    eq((px(i, dd), i.field(tf + 5, 0, 14).hex()), ((0o40755, 0, 0), "6501010000000065010100000000"), "'..' of a/b")
    eq(i.data(w["/a/b/f.txt"]), b"x\n", "f.txt")
@chk("ISO9660-SUSP-016")
def _(i, k, p):
    w = i.walk(i.pvd, "rr")
    l = w["/d/l"]
    ce = i.ent(l, "CE")[1]
    eq((le32(i.b, ce + 4), le32(i.b, ce + 12), le32(i.b, ce + 20), i.bs), (1, 2148, 207, 2048), "CE")
    eq(i.target(l), b"a" * 200, "link target")
    eq(i.field(2048, 100, 2048).count(0), 2048, "block 1 from byte 100")

# ---- run --------------------------------------------------------------------------------------------------------------------
recs = [json.loads(l) for l in open(ROOT + "/catalog/iso9660/cases.jsonl", encoding="utf-8")]
recs = {r["id"]: r for r in recs if (r.get("area") in AREAS or r["id"] in EXTRA) and r.get("status") not in ("dropped", "merged", "retired")}
routes = []
for cid, r in recs.items():
    b = r["build"] if isinstance(r["build"], list) else [r["build"]]
    ks = list(range(len(b)))
    if cid == "ISO9660-JOLIET-002":
        ks = [0, 1]
    for k in ks:
        routes.append((cid, k, b[min(k, len(b) - 1)]))
OLD = {(c, k) for c, k, r in routes if str(r.get("era", "")).startswith("older:")}
stale = [x for x in R if x[0] not in recs]
if stale:
    sys.exit(f"recipes of records that are not live: {stale}")
os.makedirs(OUT + "/work", exist_ok=True)
rows = []
env = dict(os.environ, X=X, M=M, TZ="UTC0", LC_ALL="C")
for cid, k, route in sorted(routes, key=lambda x: x[:2]):
    if ONLY and cid not in ONLY:
        continue
    if (cid, k) in OLD and (cid, k) not in R:
        rows.append((recs[cid]["id"], k, route.get("writer"), "-", "not-run", f"{route['era']}: older writer route, Phase 2's", ""))
        continue
    if (cid, k) not in R or cid not in C:
        rows.append((recs[cid]["id"], k, route.get("writer"), "-", "not-run", "no recipe here: the case came after the first runs", ""))
        continue
    SCR = f"{OUT}/tmp/{cid}.{k}"
    shutil.rmtree(SCR, ignore_errors=True)
    os.makedirs(SCR)
    img = f"{OUT}/work/{cid}.{k}.iso"
    if os.path.exists(img):
        os.unlink(img)
    script = "set -e\n" + R[(cid, k)]
    open(SCR + "/cmd.sh", "w").write(script)
    q = subprocess.run(["bash", "cmd.sh"], cwd=SCR, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, timeout=1800)
    out = q.stdout.decode("utf-8", "replace")
    lines = [l for l in out.splitlines() if l.strip()]
    bad = [l for l in lines if any(w in l.lower() for w in ("fail", "sorry", "fatal", "error", "unknown", "unrecog", "cannot", "warning", "not "))]
    msg = (bad or [""])[0]
    command = " ; ".join(l for l in R[(cid, k)].splitlines() if "$X" in l or "$M" in l).replace("$X", "xorriso").replace("$M", "mkisofs")
    writer = route.get("writer") or ("xorriso" if "$X" in R[(cid, k)] else "mkisofs")
    state, NOTE[:] = "ok", []
    produced = SCR + ("/base.iso" if route["by"] == "field-edit" else "/img.iso")
    if q.returncode or not os.path.exists(produced):
        state, msg = "refused", msg or (lines or [""])[-1]
    else:
        subprocess.run(["fallocate", "-d", produced])
        try:
            if route["by"] == "field-edit":
                command = "EDIT of: " + command
                try:
                    apply(produced, img, route["edits"], cid in ("ISO9660-VD-010", "ISO9660-VD-013", "ISO9660-PATHTABLE-004"))
                except Exception as e:
                    state, msg = "no-edit", f"{type(e).__name__}: {e}"
            else:
                os.rename(produced, img)
            if state == "ok":
                C[cid](Img(img), k, img)
                if NOTE:
                    msg = "; ".join(NOTE + ([msg] if msg else []))
        except Exception as e:
            state, msg = "wrong", f"{type(e).__name__}: {e}"
    # scratch: inputs and intermediates go; the base of a failed route stays for a look
    if state == "ok":
        shutil.rmtree(SCR, ignore_errors=True)
    if os.path.exists(img) and os.stat(img).st_blocks * 512 > 1 << 30:
        os.unlink(img)
        msg += " (image deleted: above 1 GiB allocated)"
    rows.append((recs[cid]["id"], k, writer, q.returncode, state, msg.replace("\t", " ").replace("\n", " ")[:400], command.replace("\t", " ")[:600]))
    print(cid, k, state, msg[:200] if state != "ok" else "", flush=True)
with open(OUT + ("/results-part.tsv" if ONLY else "/results.tsv"), "w", encoding="utf-8", errors="replace") as h:
    h.write("id\troute\twriter\texit\tcheck\tmessage\tcommand\n")
    for x in rows:
        h.write("\t".join(map(str, x)) + "\n")
import collections
print(dict(collections.Counter(x[4] for x in rows)), "routes", len(rows), "of", len(routes))
