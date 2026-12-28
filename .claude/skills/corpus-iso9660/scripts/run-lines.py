#!/usr/bin/env python3
"""Run the build routes of the live cases with the real writers and check the bytes each route claims (corpus-discover step 4a).

    python3 run-lines.py --cases catalog/iso9660/cases.jsonl --out DIR [--only ID,ID] [--tool mkisofs=/path/mkisofs]

Linux, as root (device nodes, foreign owners). Every image and input tree goes under DIR/work, which is emptied first.
The options come from the record; the input tree and the actions come from TREES and EXTRA below, one per case, after the record's `how`.
CHECKS states the bytes the case is about, read with isoparse.py. Field edits are applied to their base and checked the same way.
Writes DIR/results.tsv (ID, route, writer, exit, check, first error line, command). A route is `ok`, `refused` (the writer failed),
`wrong` (it ran but the form is not there) or `no-edit` (an edit's place was not found). Prints one line of counts.
"""
import argparse
import collections
import json
import os
import shutil
import socket
import stat
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import isoparse  # noqa: E402
from isoparse import le32  # noqa: E402

T0 = 992606400      # 2001-06-15 12:00:00 UTC


def ts(y, m, d, h=12, mi=0, s=0):
    import calendar
    return calendar.timegm((y, m, d, h, mi, s, 0, 0, 0))


def f(p, data=b"content\n", mode=None, t=None, own=None, at=None):
    os.makedirs(os.path.dirname(p) or ".", exist_ok=True)
    with open(p, "wb") as h:
        h.write(data)
    fix(p, mode, t, own, at)


def fix(p, mode=None, t=None, own=None, at=None):
    if own:
        os.lchown(p, *own)
    if mode is not None:
        os.chmod(p, mode)
    if t is not None:
        os.utime(p, (at if at is not None else t, t), follow_symlinks=False)


def d(p, mode=None):
    os.makedirs(p, exist_ok=True)
    if mode is not None:
        os.chmod(p, mode)


def files(*names, **k):
    def go(t):
        for i, n in enumerate(names):
            f(os.fsencode(t) + b"/" + (n if isinstance(n, bytes) else n.encode()), b"file %d\n" % i * (i + 1)) if not k.get("empty") else f(t + "/" + n, b"")
    return go


def links(**k):
    def go(t):
        for n, v in k.items():
            os.symlink(v, os.path.join(os.fsencode(t) if isinstance(v, bytes) else t, n.encode() if isinstance(v, bytes) else n))
    return go


def deep(*extra, name="FILE.TXT", top="d", keep=None, many=0):
    def go(t):
        p = t + "/" + "/".join(f"{top}{i}" for i in range(1, 9))
        d(p)
        if many:
            for i in range(many):
                f(f"{p}/f{i:02}", b"")
        else:
            f(p + "/" + name)
        for e in extra:
            d(t + "/" + e)
        if keep:
            f(t + "/" + keep, b"keep\n")
    return go


def nodes(**k):
    def go(t):
        for n, (kind, ma, mi) in k.items():
            os.mknod(t + "/" + n, 0o666 | (stat.S_IFCHR if kind == "c" else stat.S_IFBLK), os.makedev(ma, mi))
            os.chmod(t + "/" + n, 0o666)
    return go


def seq(*fs):
    def go(t):
        for x in fs:
            x(t)
    return go


def special(t):
    os.mkfifo(t + "/pipe")
    s = socket.socket(socket.AF_UNIX)
    cwd = os.getcwd()
    os.chdir(t)
    s.bind("sock")
    os.chdir(cwd)
    s.close()


def modes(t):
    f(t + "/suid", mode=0o4755)
    f(t + "/sgid", mode=0o2755)
    d(t + "/sticky", 0o1777)
    f(t + "/none", mode=0)
    d(t + "/nodir", 0)


def shared(t):
    f(t + "/e1", b"", 0o644, T0)
    f(t + "/e2", b"", 0o644, T0 + 1000)
    os.mkfifo(t + "/p")
    os.utime(t + "/p", (T0 + 2000, T0 + 2000))


def hard(t):
    f(t + "/a.txt")
    os.link(t + "/a.txt", t + "/b.txt")


def longpath(t):
    p = t
    for i in range(1, 8):
        p += f"/D{i}_" + "A" * 28
    f(p + "/" + "F" * 27 + ".TXT")


def seven(t):
    p = t
    for c in "ABCDEFG":
        p += "/" + c * 31
    f(p + "/" + "H" * 27 + ".TXT")


def same(t):
    for r in "ab":
        d(f"{t}/{r}/d2/d3/d4/d5/d6/d7/same")
        f(f"{t}/{r}/d2/d3/d4/d5/d6/d7/same/in_{r}")
    f(f"{t}/a/d2/d3/d4/d5/d6/d7/same/e1/e2/e3/e4/e5/e6/deep.txt")


def pax(entries):
    """A pax archive beside the tree: a.txt with the given time keywords."""
    def go(t):
        body = b"content\n"
        recs = b""
        for k, v in entries:
            s = f" {k}={v}\n"
            n = len(s) + 1
            while len(str(n)) + len(s) != n:
                n = len(str(n)) + len(s)
            recs += f"{n}{s}".encode()

        def hdr(name, size, typ, mt):
            h = bytearray(512)
            h[0:len(name)] = name.encode()
            h[100:108] = b"0000644\0"
            h[108:116] = h[116:124] = b"0000000\0"
            h[124:136] = b"%011o\0" % size
            h[136:148] = b"%011o\0" % mt
            h[148:156] = b"        "
            h[156:157] = typ
            h[257:265] = b"ustar\x0000"
            h[148:156] = b"%06o\0 " % sum(h)
            return bytes(h)
        pad = lambda b: b + b"\0" * (-len(b) % 512)
        mt = int(dict(entries)["mtime"])
        with open(t + ".pax", "wb") as h:
            h.write(hdr("PaxHeader", len(recs), b"x", mt) + pad(recs) + hdr("a.txt", len(body), b"0", mt) + pad(body) + b"\0" * 1024)
    return go


def acl(t):
    f(t + "/a.txt", t=T0, at=T0 + 86400)


def sparse(t):
    """An encoded sparse file section by RRIP 1.12 4.1.7.1: header block, index block of depth 1, two 256-byte data blocks."""
    import struct
    both = lambda n: struct.pack("<I", n) + struct.pack(">I", n)
    head = b"SF\x15\x01" + both(0) + both(1024) + b"\x01"
    empty = 0x80000000
    table = b"".join(both(n) for n in [16, empty, empty, 17] + [empty] * 252)
    f(t + "/sparse.bin", head.ljust(2048, b"\0") + table + b"A" * 256 + b"B" * 256)


L200 = "n" * 200
TREES = {
    "ISO9660-DIR-001": lambda t: d(t + "/EMPTY"), "ISO9660-DIR-002": files(*[f"F{i:02}.DAT" for i in range(60)], empty=1),
    "ISO9660-DIR-003": files(*[f"FL{i:02}.TXT" for i in range(50)], empty=1), "ISO9660-DIR-004": files(*[f"F{i:02}.DAT" for i in range(30)], empty=1),
    "ISO9660-DIR-005": files("A.TXT", "B.TXT"),
    "ISO9660-DIR-006": lambda t: f(t + "/D1/D2/D3/D4/D5/D6/D7/D8/D9/F.TXT"), "ISO9660-DIR-007": seven, "ISO9660-DIR-008": files("A.TXT"),
    "ISO9660-DIR-009": deep(name="F.TXT", top="Z"), "ISO9660-DIR-010": files("F.TXT"),
    "ISO9660-FLAGS-001": seq(files("shown.txt", "hidden.txt"), lambda t: f(t + "/hdir/inner.txt")),
    "ISO9660-FLAGS-002": lambda t: (f(t + "/aaa.txt", b"associated"), f(t + "/aab.txt", b"ordinary file")),
    "ISO9660-FLAGS-003": lambda t: f(t + "/xar.bin", b"\0" * 2048 + b"D" * 2048),

    "ISO9660-NAME-001": files("name.ext"), "ISO9660-NAME-002": files("NAME"), "ISO9660-NAME-003": files(".ext"), "ISO9660-NAME-004": files("NAME.EXT;2"),
    "ISO9660-NAME-005": files("NAMEA.TXT", "NAMEB.TXT"), "ISO9660-NAME-006": files("NAME", "OTHER.EXT"),

    "ISO9660-NAME-007": lambda t: (f(t + "/abcdefghijklmnopqrstuvwxyz.abcd"), f(t + "/ABCDEFGHIJKLMNOPQRSTUVWXYZ01234/B.TXT")),
    "ISO9660-NAME-009": files("Read Me (1)+x!.Txt", "Tail .dat"), "ISO9660-NAME-010": files("a.tar.gz", "c;d.txt"),
    "ISO9660-NAME-011": lambda t: [f(f"{t}/{n}/F.TXT") for n in ("my.dir", "longdirectory.v2", "abcdefghijklmnopqrstuvwxyz0.abc")],
    "ISO9660-NAME-012": files("README.TXT", "readme.txt"), "ISO9660-NAME-013": files(b"caf\xc3\xa9.txt"), "ISO9660-NAME-014": lambda t: f(t + "/A/F.TXT"),
    "ISO9660-RRATTR-001": lambda t: f(t + "/a.txt", mode=0o640, own=(1000, 100)), "ISO9660-RRATTR-002": lambda t: f(t + "/a.txt", mode=0o640, own=(1000, 100)),
    "ISO9660-RRATTR-003": lambda t: (d(t + "/dir1", 0o750), os.chown(t + "/dir1", 1000, 0), os.chmod(t, 0o751)), "ISO9660-RRATTR-004": modes,
    "ISO9660-RRATTR-005": files("a.txt"), "ISO9660-RRATTR-006": hard, "ISO9660-RRATTR-007": special, "ISO9660-RRATTR-008": nodes(null=("c", 1, 3), sda=("b", 8, 1)),
    "ISO9660-RRATTR-009": nodes(null=("c", 1, 3), sda=("b", 8, 1)), "ISO9660-RRATTR-010": lambda t: f(t + "/a.txt", t=ts(2001, 1, 1), at=ts(2002, 2, 2)),
    "ISO9660-RRATTR-011": lambda t: f(t + "/a.txt", t=ts(2002, 2, 2, 0), at=ts(2003, 3, 3, 0)), "ISO9660-RRATTR-012": files("a.txt"),
    "ISO9660-RRATTR-013": lambda t: (f(t + "/a.txt", t=ts(2200, 6, 15)), f(t + "/b.txt", t=T0)),
    "ISO9660-RRATTR-014": lambda t: (f(t + "/a.txt", t=ts(1960, 6, 15)), f(t + "/b.txt", t=ts(2050, 6, 15))), "ISO9660-RRATTR-015": sparse, "ISO9660-RRLINK-009": files("a.txt"),
    "ISO9660-RRATTR-016": nodes(dev=("c", 4, 300)), "ISO9660-RRATTR-018": lambda t: f(t + "/a.txt", t=-1, at=T0), "ISO9660-RRATTR-019": nodes(null=("c", 1, 3)),
    "ISO9660-RRLINK-001": seq(lambda t: f(t + "/dir1/dir2/file.txt"), links(link="dir1/dir2/file.txt")),
    "ISO9660-RRLINK-002": links(abs="/usr/share/doc", root="/"), "ISO9660-RRLINK-003": links(l_mix="../a/./b", l_mix2="c/./d", l_dot=".", l_up=".."),
    "ISO9660-RRLINK-004": links(mid="a//b", trail="a/b/"), "ISO9660-RRLINK-005": links(link="a" * 248 + "b" * 7),
    "ISO9660-RRLINK-006": links(link="/".join(c * 100 for c in "abc")), "ISO9660-RRLINK-007": seq(files("target.txt"), links(link="target.txt")),

    "ISO9660-RRLINK-008": seq(files(b"caf\xc3\xa9", b"na\xefve"), links(l1=b"caf\xc3\xa9", l2=b"na\xefve")),
    "ISO9660-RRNAME-001": files("Long Mixed-Case Name.txt"), "ISO9660-RRNAME-002": lambda t: f(t + "/DOCS/readme.txt"), "ISO9660-RRNAME-003": files("x" * 200),
    "ISO9660-RRNAME-004": files("a" * 255), "ISO9660-RRNAME-005": files(b"caf\xc3\xa9", b"na\xefve"),
    "ISO9660-RRNAME-006": files("Case.txt", "case.txt", "with space", "a.b.c", "trail.", "semi;1"), "ISO9660-RRNAME-007": lambda t: f(t + "/sub/a.txt"),
    "ISO9660-RRNAME-008": seq(files("a.txt"), lambda t: d(t + "/sub"), links(link="a.txt")),
    "ISO9660-RRRELOC-001": deep(), "ISO9660-RRRELOC-003": deep(), "ISO9660-RRRELOC-004": deep(keep="rr_moved/KEEP.TXT"), "ISO9660-RRRELOC-005": deep(), "ISO9660-RRRELOC-006": same,
    "ISO9660-RRRELOC-007": deep(many=40),
    "ISO9660-SUSP-001": seq(lambda t: f(t + "/a long lowercase name.txt", mode=0o640), lambda t: d(t + "/sub"), links(link="sub")),

    "ISO9660-SUSP-002": seq(files("a long lowercase name.txt"), lambda t: d(t + "/sub")), "ISO9660-SUSP-003": files("a.txt"),
    "ISO9660-SUSP-004": files("a.txt"), "ISO9660-SUSP-005": acl, "ISO9660-SUSP-006": files("subject.txt"), "ISO9660-SUSP-007": files("subject,fff"),
    "ISO9660-SUSP-008": lambda t: f(f"{t}/D/{L200}", b""), "ISO9660-SUSP-009": lambda t: [f(f"{t}/D/{i}" + "n" * 199, b"") for i in range(1, 6)],
    "ISO9660-SUSP-010": lambda t: [f(f"{t}/D/{i:02}" + "n" * 198, b"") for i in range(1, 41)], "ISO9660-SUSP-011": lambda t: f(f"{t}/D/{L200}", b""),
    "ISO9660-SUSP-014": lambda t: (d(t + "/d"), os.symlink("a" * 200, t + "/d/l")),
    "ISO9660-TIME-001": lambda t: f(t + "/FILE.TXT", t=T0), "ISO9660-TIME-002": lambda t: f(t + "/FILE.TXT", t=T0), "ISO9660-TIME-006": lambda t: f(t + "/FILE.TXT", t=T0),
    "ISO9660-TIME-004": lambda t: (f(t + "/Y2038.TXT", t=ts(2038, 6, 15)), f(t + "/Y2155.TXT", t=ts(2155, 6, 15))),
    "ISO9660-TIME-005": lambda t: (f(t + "/Y1902.TXT", t=ts(1902, 6, 15)), f(t + "/Y1969.TXT", t=ts(1969, 7, 20))),
}
# Trees, native xorriso actions and environments of single routes: (ID, route) or ID. `after` follows -map.
N9 = {0: files("ABCDEFGHIJKLMNOPQRSTUVWXYZ012345.ABCD"), 2: files("B" * 88 + ".BIN"), 3: files("A" * 203 + ".BIN"), 4: files("A" * 203 + ".BIN")}
TREE_AT = {("ISO9660-NAME-008", i): N9[i if i != 1 else 0] for i in range(5)}
TREE_AT.update({("ISO9660-RRRELOC-003", 0): deep("rr_moved"), ("ISO9660-RRRELOC-004", 1): deep(keep="RELOC/KEEP.TXT"), ("ISO9660-RRRELOC-004", 2): deep(keep="KEEP.TXT"),
                ("ISO9660-RRLINK-004", 2): links(mid="a//b"), ("ISO9660-RRATTR-013", 1): lambda t: f(t + "/a.txt", t=ts(2200, 6, 15)),
                ("ISO9660-RRATTR-011", 0): pax([("mtime", ts(2002, 2, 2, 0))])})
PAX = {("ISO9660-RRATTR-011", 0), }
AFTER = {
    "ISO9660-RRATTR-004": ["-chmod", "04755", "/suid", "--", "-chmod", "02755", "/sgid", "--", "-chmod", "01777", "/sticky", "--", "-chmod", "0000", "/none", "/nodir", "--"],
    "ISO9660-RRATTR-005": ["-chown", "100000", "/a.txt", "--", "-chgrp", "200000", "/a.txt", "--"],
    "ISO9660-RRATTR-013": ["-alter_date", "m", "2200.06.15.120000", "/a.txt", "--", "-alter_date", "m", "1850.06.15.120000", "/b.txt", "--"],

    "ISO9660-SUSP-004": ["-setfattr", "user.comment", "hello", "/a.txt", "--"],
    "ISO9660-SUSP-005": ["-setfattr", "user.comment", "hello", "/a.txt", "--", "-alter_date", "a", "2010.01.02.030405", "/a.txt", "--"],
}
TZ = {("ISO9660-TIME-001", 0): "IST-5:30", ("ISO9660-TIME-001", 1): "NST3:30", ("ISO9660-TIME-002", 0): "AAA12", ("ISO9660-TIME-002", 1): "BBB-13", "ISO9660-RRATTR-014": "EST5"}

# ---- what each case claims ---------------------------------------------------------------------------------------------------


def ids(*want, tree="plain"):
    def go(i):
        have = [r.plain for r in i.recs]
        return [f"no {w!r} in {[h[-60:] for h in have][:8]}" for w in want if "/" + w not in have]
    return go


def names(*want):
    def go(i):
        have = [r.rr for r in i.recs]
        return [f"no {w[-50:]!r}" for w in want if "/" + w not in have]
    return go


def tgt(**k):
    def go(i):
        out = []
        for n, w in k.items():
            w = w.encode() if isinstance(w, str) else w
            g = i.target(i.find(n))
            if g != w:
                out.append(f"{n} -> {g[:60]!r}")
        return out
    return go


def px(path, mode=None, links=None, uid=None, gid=None, length=None):
    def go(i):
        s, o, n, a = i.ent(i.find(path), "PX")
        got = dict(mode=le32(i.b, o + 4), links=le32(i.b, o + 12), uid=le32(i.b, o + 20), gid=le32(i.b, o + 28), length=n)
        want = dict(mode=mode, links=links, uid=uid, gid=gid, length=length)
        return [f"{path} PX {k} {got[k]:#o}" if k == "mode" else f"{path} PX {k} {got[k]}" for k, v in want.items() if v is not None and got[k] != v]
    return go


def pn(path, hi, lo):
    def go(i):
        s, o, n, a = i.ent(i.find(path), "PN")
        g = (le32(i.b, o + 4), le32(i.b, o + 12))
        return [] if g == (hi, lo) else [f"{path} PN {g[0]:#x},{g[1]:#x}"]
    return go


def tf(path, flags, *stamps):
    def go(i):
        s, o, n, a = i.ent(i.find(path), "TF")
        fl = i.b[o + 4]
        w = 17 if fl & 128 else 7
        out = [] if fl == flags else [f"{path} TF flags {fl:#x}"]
        got = [bytes(i.b[o + 5 + k * w:o + 5 + k * w + w]) for k in range(bin(fl & 127).count("1"))]
        return out + [f"{path} stamp {k} {got[k].hex() if k < len(got) else None}" for k, w2 in enumerate(stamps) if w2 is not None and (k >= len(got) or got[k] != w2)]
    return go


def date(path, h):
    return lambda i: [] if i.find(path).date == bytes.fromhex(h) else [f"{path} date {i.find(path).date.hex()}"]


def flag(path, v):
    return lambda i: [] if i.find(path).flags == v else [f"{path} flags {i.find(path).flags:#x}"]


def has(path, *sigs):
    def go(i):
        h = [e[0] for e in i.find(path).sue]
        return [f"{path} has {h}" for s in sigs if s not in h][:1]
    return go


def lacks(path, *sigs):
    return lambda i: [f"{path} has {s}" for s in sigs if s in [e[0] for e in i.find(path).sue]]


def er(*want):
    def go(i):
        g = [bytes(i.b[o + 8:o + 8 + i.b[o + 4]]).decode() for s, o, n, a in i.recs[0].sue if s == "ER"]
        return [] if g == list(want) else [f"ER {g}"]
    return go


def areas(path, n):
    return lambda i: [] if max(e[3] for e in i.find(path).sue) >= n else [f"{path} has {max(e[3] for e in i.find(path).sue)} areas"]


def rootlen(n):
    return lambda i: [] if i.recs[0].size == n else [f"root length {i.recs[0].size}"]


def reloc(base="/d1/d2/d3/d4/d5/d6/d7", name="d8", into="/rr_moved", re=True):
    def go(i):
        ph = [r for r in i.recs if r.rr == base + "/" + name]
        mv = [r for r in i.recs if r.rr == into + "/" + name]
        out = []
        if not ph or "CL" not in [e[0] for e in ph[0].sue]:
            out.append("no CL placeholder at the original path")
        if not mv:
            return out + [f"no {into}/{name}"]
        if re and "RE" not in [e[0] for e in mv[0].sue]:
            out.append("moved record has no RE")
        dd = i.dir(mv[0].ext, mv[0].size)[1]
        if "PL" not in [e[0] for e in i.susp(dd, i.skip)]:
            out.append("no PL in '..'")
        if ph and not out and le32(i.b, i.ent(ph[0], "CL")[1] + 4) not in [r.ext for r in mv]:
            out.append("CL names another block")
        return out
    return go


def allof(*fs):
    return lambda i: [x for g in fs for x in g(i)]


def short(y, m, dd, h=0, mi=0, s=0, z=0):
    return bytes([y - 1900, m, dd, h, mi, s, z & 255])


D = "/d1/d2/d3/d4/d5/d6/d7/d8"
CHECKS = {
    "ISO9660-DIR-001": lambda i: [] if [r.plain for r in i.recs] == ["/.", "/..", "/EMPTY", "/EMPTY/.", "/EMPTY/.."] else [str([r.plain for r in i.recs])],
    "ISO9660-DIR-002": allof(rootlen(4096), lambda i: [] if i.find("F47.DAT").o % 2048 == 0 and i.find("F46.DAT").end % 2048 == 2042 else ["F47 not first of sector 2"]),
    "ISO9660-DIR-003": allof(rootlen(4096), lambda i: [] if i.find("FL44.TXT").end % 2048 == 0 else ["FL44 does not end the sector"]),
    "ISO9660-DIR-004": lambda i: [] if i.find("F22.DAT").o % 2048 == 992 else [f"F22 at {i.find('F22.DAT').o % 2048}"],
    "ISO9660-DIR-005": lambda i: [] if i.find("A.TXT").len == 54 and i.b[i.find("A.TXT").su + 6:i.find("A.TXT").su + 8] == b"XA" else ["no 14-byte XA record"],

    "ISO9660-DIR-006": ids("D1/D2/D3/D4/D5/D6/D7/D8/D9/F.TXT;1"),
    "ISO9660-DIR-007": lambda i: [] if any(r.plain.count("/") == 8 and r.fi == 33 for r in i.recs) else ["no 33-byte name at level 8"],
    "ISO9660-DIR-008": lambda i: [] if le32(i.b, i.find("A.TXT").o + 28) == 0 else ["sequence number"],

    "ISO9660-DIR-009": lambda i: [] if le32(i.b, i.ent(next(r for r in i.recs if r.rr.endswith("Z7/Z8")), "CL")[1] + 4) < next(r for r in i.recs if r.rr.endswith("Z6/Z7")).ext else ["Z8 not below Z7"],
    "ISO9660-DIR-010": allof(ids("F.TXT;1"), lambda i: [] if i.recs[0].xar == 1 else ["no XAR length"]),
    "ISO9660-FLAGS-001": allof(flag("hidden.txt", 1), flag("hdir", 3), flag("shown.txt", 0)),
    "ISO9660-FLAGS-002": lambda i: [] if [(r.plain, r.flags) for r in i.recs[2:]] == [("/AAA.TXT;1", 4), ("/AAA.TXT;1", 0)] else ["records"],
    "ISO9660-FLAGS-003": allof(flag("XAR.BIN", 0x18), lambda i: [] if i.data(i.find("XAR.BIN")) == b"D" * 2048 else ["data"]),

    "ISO9660-NAME-001": ids("NAME.EXT;1"), "ISO9660-NAME-002": ids("NAME.;1"), "ISO9660-NAME-003": ids(".EXT;1"), "ISO9660-NAME-004": ids("NAME.EXT;2"),
    "ISO9660-NAME-005": ids("NAMEX.TXT;2", "NAMEX.TXT;1"), "ISO9660-NAME-006": ids("NAME.", "OTHER.EXT"),
    "ISO9660-NAME-007": ids("ABCDEFGHIJKLMNOPQRSTUVWXYZ.ABCD;1", "ABCDEFGHIJKLMNOPQRSTUVWXYZ01234"), "ISO9660-NAME-009": ids("Read Me (1)+x!.Txt;1", "Tail .dat;1"),
    "ISO9660-NAME-010": ids("A.TAR.GZ;1", "C;D.TXT;1"), "ISO9660-NAME-011": ids("MY.DIR", "LONGDIRECTORY.V2", "ABCDEFGHIJKLMNOPQRSTUVWXYZ0.ABC"),
    "ISO9660-NAME-012": ids("README.TXT;1", "readme.txt;1"), "ISO9660-NAME-013": ids("caf\xc3\xa9.txt"), "ISO9660-NAME-014": ids("A", "A/F.TXT;1"),
    "ISO9660-RRATTR-001": px("a.txt", 0o100640, 1, 1000, 100, 36), "ISO9660-RRATTR-002": px("a.txt", 0o100640, 1, 1000, 100, 44),
    "ISO9660-RRATTR-003": allof(px("dir1/.", 0o40750, uid=1000), px("/", 0o40751)),
    "ISO9660-RRATTR-004": allof(px("suid", 0o104755), px("sgid", 0o102755), px("sticky", 0o41777), px("none", 0o100000), px("nodir", 0o40000)),
    "ISO9660-RRATTR-005": px("a.txt", uid=100000, gid=200000),
    "ISO9660-RRATTR-006": allof(px("a.txt", links=2), px("b.txt", links=2), lambda i: [] if i.find("a.txt").ext == i.find("b.txt").ext else ["two extents"]),
    "ISO9660-RRATTR-007": allof(lambda i: [] if le32(i.b, i.ent(i.find("pipe"), "PX")[1] + 4) >> 12 == 1 and le32(i.b, i.ent(i.find("sock"), "PX")[1] + 4) >> 12 == 12 else ["types"]),
    "ISO9660-RRATTR-008": allof(pn("null", 1, 3), pn("sda", 8, 1)), "ISO9660-RRATTR-009": allof(pn("null", 0, 0x103), pn("sda", 0, 0x801)),
    "ISO9660-RRATTR-010": allof(tf("a.txt", 0x0E, short(2001, 1, 1, 12), short(2002, 2, 2, 12)), ),

    "ISO9660-RRATTR-012": tf("a.txt", 0x7F, *[short(2000 + k, k, k) for k in range(1, 8)]), "ISO9660-RRATTR-014": tf("a.txt", 0x0E, short(1960, 6, 15, 7, z=-20)),
    "ISO9660-RRATTR-015": lambda i: [] if [e[0] for e in i.find("sparse.bin").sue] == ["PX", "SF", "PD", "NM"] and i.find("sparse.bin").size == 4608 and b"IEEE_1282" in i.b else ["entries"],
    "ISO9660-RRLINK-009": allof(tgt(**{"a.txt": "not-a-link-just-txt"}), has("a.txt", "PX", "NM")), "ISO9660-SUSP-015": allof(tgt(**{"d/l": "a" * 200}), lambda i: [] if le32(i.b, i.ent(i.find("d/l"), "CE")[1] + 12) == 1948 else ["offset"]),
    "ISO9660-RRATTR-017": tf("a.txt", 0x0E, bytes(7)), "ISO9660-RRATTR-018": tf("a.txt", 0x8E, b"0" * 16 + b"\0"),
    "ISO9660-RRATTR-019": lambda i: [] if [e[0] for e in i.find("null").sue if e[0] in ("PX", "PN")] == ["PN", "PX"] else ["order"],
    "ISO9660-RRATTR-020": lambda i: [] if [i.b[o + 4] for s, o, n, a in i.find("a.txt").sue if s == "TF"] == [2, 4] and i.find("a.txt").nm == b"a.txt" else ["TF entries"],

    "ISO9660-RRLINK-001": tgt(link="dir1/dir2/file.txt"), "ISO9660-RRLINK-003": tgt(l_mix="../a/./b", l_mix2="c/./d", l_dot=".", l_up=".."),
    "ISO9660-RRLINK-005": tgt(link="a" * 248 + "b" * 7), "ISO9660-RRLINK-006": allof(tgt(link="/".join(c * 100 for c in "abc")), areas("link", 1)),
    "ISO9660-RRLINK-007": tgt(link="target.txt"),
    "ISO9660-RRLINK-008": tgt(l1=b"caf\xc3\xa9", l2=b"na\xefve"),
    "ISO9660-RRNAME-001": names("Long Mixed-Case Name.txt"), "ISO9660-RRNAME-002": allof(names("DOCS"), lacks("DOCS", "NM"), has("DOCS", "PX")),
    "ISO9660-RRNAME-004": names("a" * 255), "ISO9660-RRNAME-005": names("caf\xc3\xa9", "na\xefve"),
    "ISO9660-RRNAME-006": names("Case.txt", "case.txt", "with space", "a.b.c", "trail.", "semi;1"),
    "ISO9660-RRNAME-007": lambda i: [] if [(i.b[e[1] + 2], i.b[e[1] + 4]) for r in i.recs[:2] for e in r.sue if e[0] == "NM"] == [(5, 2), (5, 4)] else ["NM of . and .."],
    "ISO9660-RRNAME-008": lambda i: [] if [i.b[i.ent(i.find(p), "RR")[1] + 4] for p in ("a.txt", "link", "/")] == [0x89, 0x8D, 0x81] else ["RR flags"],
    "ISO9660-RRNAME-009": names("a" * 256),

    "ISO9660-RRRELOC-001": reloc(), "ISO9660-RRRELOC-002": reloc(), "ISO9660-RRRELOC-003": reloc(), "ISO9660-RRRELOC-005": reloc(), "ISO9660-RRRELOC-007": allof(reloc(), lambda i: [] if i.find("/rr_moved/d8").size > 2048 else ["one block"]),
    "ISO9660-RRRELOC-006": allof(reloc("/a/d2/d3/d4/d5/d6/d7", "same"), reloc("/b/d2/d3/d4/d5/d6/d7", "same", re=False), lambda i: [] if sum("CL" in [e[0] for e in r.sue] for r in i.recs) == 3 else ["CL count"]),


    "ISO9660-SUSP-001": allof(has("/", "SP", "ER"), px("a long lowercase name.txt", 0o100640), names("sub"), tgt(link="sub")),

    "ISO9660-SUSP-002": allof(names("a long lowercase name.txt"), lambda i: [] if i.skip == 14 else [f"skip {i.skip}"]), "ISO9660-RRLINK-004": tgt(mid="a//b", trail="a/b/"),
    "ISO9660-SUSP-004": allof(er("RRIP_1991A", "AAIP_0200"), has("a.txt", "ES", "NM", "PX")),
    "ISO9660-SUSP-005": lambda i: [] if [e[0] for e in i.find("a.txt").sue if e[0] in ("NM", "AL", "TF")] == ["NM", "AL", "TF"] else [str([e[0] for e in i.find("a.txt").sue])],
    "ISO9660-SUSP-006": lambda i: [] if [e[0] for e in i.find("subject.txt").sue] == ["PX", "PD", "NM"] else [str([e[0] for e in i.find("subject.txt").sue])],
    "ISO9660-SUSP-007": lambda i: [] if i.find("subject,fff").sue[-1][0] == "ST" and i.b[i.find("subject,fff").sue[-1][1] + 4:][:11].lstrip(b"\0")[:9] == b"ARCHIMEDE" else ["no ST with a tail"],

    "ISO9660-SUSP-008": allof(names("D/" + L200), areas("D/" + L200, 1), areas("/", 1)),
    "ISO9660-SUSP-009": allof(names(*[f"D/{k}" + "n" * 199 for k in range(1, 6)]), lambda i: [] if len({le32(i.b, i.ent(i.find(f"D/{k}" + "n" * 199), "CE")[1] + 4) for k in range(1, 6)}) == 1 else ["areas in several blocks"]),
    "ISO9660-SUSP-010": allof(names(*[f"D/{k:02}" + "n" * 198 for k in range(1, 41)]), lambda i: [] if [k for k in range(1, 41) if max(e[3] for e in i.find(f"D/{k:02}" + "n" * 198).sue) == 2] == [19, 37] else ["chained: " + str([k for k in range(1, 41) if max(e[3] for e in i.find(f"D/{k:02}" + "n" * 198).sue) == 2])]),
    "ISO9660-SUSP-011": lambda i: [] if i.recs[-1].nm == b"n" * 146 + b"xyz" + b"n" * 54 else [f"name {len(i.recs[-1].nm)}"],

    "ISO9660-SUSP-012": lambda i: [] if i.recs[-1].nm.endswith(b"tail") and i.recs[-1].sue[-1][3] == 31 else [f"{i.recs[-1].sue[-1]}"],
    "ISO9660-SUSP-013": lambda i: [] if i.recs[-1].nm.endswith(b"tail") and i.recs[-1].sue[-1][3] == 1 else ["name"],
    "ISO9660-SUSP-014": allof(tgt(**{"d/l": "a" * 200}), lambda i: [] if le32(i.b, i.ent(i.find("d/l"), "CE")[1] + 12) == 1841 else ["offset"]),
    "ISO9660-TIME-003": date("FILE.TXT", "00" * 7), "ISO9660-TIME-004": allof(date("Y2038.TXT", "8a060f0c000000"), date("Y2155.TXT", "ff060f0c000000")),
    "ISO9660-TIME-005": allof(date("Y1902.TXT", "02060f0c000000"), date("Y1969.TXT", "4507140c000000")), "ISO9660-TIME-006": date("FILE.TXT", "65060f0c000000"),
}
CHECK_AT = {("ISO9660-NAME-008", k): ids(v) for k, v in {0: "ABCDEFGHIJKLMNOPQRSTUVWXYZ012345.ABCD", 1: "ABCDEFGHIJKLMNOPQRSTUVWXYZ012345.ABCD", 2: "B" * 88 + ".BIN", 3: "A" * 203 + ".BIN", 4: "A" * 217 + ".BIN"}.items()}
CHECK_AT.update({
    ("ISO9660-RRATTR-011", 0): tf("a.txt", 2, short(2002, 2, 2)), ("ISO9660-RRATTR-011", 1): allof(tf("a.txt", 2, short(2002, 2, 2)), date("a.txt", "64010100000000")),
    ("ISO9660-RRATTR-003", 1): allof(px("dir1/.", 0o40750), px("dir1", 0o40700)),
    ("ISO9660-RRATTR-013", 0): allof(tf("a.txt", 0x8E, b"2200061512000000\0"), tf("b.txt", 0x8E, b"1850061512000000\0")), ("ISO9660-RRATTR-013", 1): tf("a.txt", 0x8E, b"2200061512000000\0"),
    ("ISO9660-RRATTR-016", 0): pn("dev", 0, 0x10042C), ("ISO9660-RRATTR-016", 1): pn("dev", 4, 300), ("ISO9660-RRATTR-016", 2): pn("dev", 4, 300), ("ISO9660-RRATTR-016", 3): pn("dev", 0, 0x10042C),
    ("ISO9660-RRLINK-002", 0): tgt(abs="/usr/share/doc"), ("ISO9660-RRLINK-002", 1): tgt(abs="/usr/share/doc", root="/"),
    ("ISO9660-RRLINK-004", 2): tgt(mid="a//b"),
    ("ISO9660-RRNAME-003", 0): names("x" * 200), ("ISO9660-RRNAME-003", 1): names("x" * 200), ("ISO9660-RRNAME-003", 2): names("Long Mixed-Case.txt"),
    ("ISO9660-RRRELOC-004", 0): allof(reloc(), names("rr_moved/KEEP.TXT")), ("ISO9660-RRRELOC-004", 1): allof(reloc(into="/RELOC"), names("RELOC/KEEP.TXT")),
    ("ISO9660-RRRELOC-004", 2): allof(reloc(into=""), names("KEEP.TXT")), ("ISO9660-SUSP-003", 0): er("IEEE_1282"), ("ISO9660-SUSP-003", 1): er("IEEE_P1282"),
    ("ISO9660-TIME-001", 0): date("FILE.TXT", "65060f111e0016"), ("ISO9660-TIME-001", 1): date("FILE.TXT", "65060f081e00f2"),
    ("ISO9660-TIME-002", 0): date("FILE.TXT", "65060f000000d0"), ("ISO9660-TIME-002", 1): date("FILE.TXT", "65061001000034"),
})


def opts(route):
    """The route's options as command-line words, from strings and {option, value} objects."""
    out = []
    for o in route.get("options", []):
        if isinstance(o, str):
            out += o.split(" ")
        else:
            k, v = o["option"].split(":", 1)[1], str(o.get("value", "on"))
            out += [k] if v == "on" and not o["option"].startswith("xorriso:") else [k, v]
    return out


def command(route, short_id, img, tree, tools, at):
    w, o = route["writer"], opts(route)
    t = tools.get(w, w)
    if w == "xorriso":
        pre = [t, "-no_rc", "-report_about", "WARNING"]
        if "-as" in o:
            k = o.index("-as")
            return pre + o[:k] + ["-as", "mkisofs", *o[k + 2:], "-o", img, tree]
        return pre + ["-outdev", img] + o + ["-map", tree, "/"] + AFTER.get(short_id, []) + ["-commit"]
    if w in ("mkisofs", "genisoimage"):
        return [t, "-quiet", *o, "-o", img, tree]
    if w == "makefs":
        fmt = o[o.index("-o") + 1] if "-o" in o else ",".join(o)
        return [t, "-t", "cd9660", "-o", fmt, img, tree]
    if w == "bsdtar":
        o = [x for x in o if x not in ("--format", "iso9660")]
        return [t, "--format", "iso9660"] + (["--options", ",".join(o)] if o else []) + (["-cf", img, "@" + tree + ".pax"] if at in PAX else ["-cf", img, "-C", tree, "."])
    raise KeyError(w)


def base_of(route, cid):
    """Writer route a `fresh image` edit starts from, read from its `how` (the first writer named and the options after it)."""
    how = route["how"]
    if cid == "ISO9660-RRATTR-019":
        return {"writer": "mkisofs", "options": ["-R", "-rrip110"]}
    if "mkisofs -R -long-rr-time" in how:
        return {"writer": "mkisofs", "options": ["-R", "-long-rr-time"]}
    if "-compliance new_rr" in how:
        return {"writer": "xorriso", "options": ["-rockridge", "on", "-compliance", "new_rr"]}
    if "mkisofs -iso-level 4" in how:
        return {"writer": "mkisofs", "options": ["-iso-level", "4"]}
    if "xorriso -as mkisofs -iso-level 1" in how:
        return {"writer": "xorriso", "options": ["-as", "mkisofs", "-iso-level", "1"]}
    if "xorriso -as mkisofs --norock" in how:
        return {"writer": "xorriso", "options": ["-as", "mkisofs", "--norock"]}
    if "mkisofs -R" in how:
        return {"writer": "mkisofs", "options": ["-R"]}
    if "Base: mkisofs" in how:
        return {"writer": "mkisofs", "options": []}
    return {"writer": "xorriso", "options": ["-rockridge", "on"]}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--cases", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--only", default="")
    ap.add_argument("--tool", action="append", default=[])
    a = ap.parse_args()
    tools = dict(t.split("=", 1) for t in a.tool)
    os.umask(0o022)
    work = os.path.join(a.out, "work")
    shutil.rmtree(work, ignore_errors=True)
    os.makedirs(work)
    recs = {r["id"]: r for r in map(json.loads, open(a.cases, encoding="utf-8")) if r["status"] != "retired"}
    v = subprocess.run([tools.get("mkisofs", "mkisofs"), "--version"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT).stdout
    if b"genisoimage" in v:
        sys.exit("mkisofs is genisoimage here: give --tool mkisofs=<the schilytools program>")
    only = set(filter(None, a.only.split(",")))
    rows, count = [], collections.Counter()

    def build(cid, route, k, tag):
        tree, img = f"{work}/{tag}", f"{work}/{tag}.iso"
        d(tree)
        (TREE_AT.get((cid, k)) or TREES[cid])(tree)
        cmd = command(route, cid, img, tree, tools, (cid, k))
        env = dict(os.environ, TZ=TZ.get((cid, k)) or TZ.get(cid) or "UTC0", LC_ALL="C")
        p = subprocess.run(cmd, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, timeout=120)
        lines = [x for x in p.stdout.decode("latin1").splitlines() if x.strip()]
        bad = [x for x in lines if any(w in x.lower() for w in ("fail", "sorry", "fatal", "error", "unknown", "unrecog", "cannot", "not "))]
        return img, p.returncode, (bad or lines or [""])[0][:200], " ".join(cmd).replace(work + "/", "")

    def run(cid, k, route):
        tag = f"{cid}.{k}"
        if route["by"] == "writer":
            img, rc, err, cmd = build(cid, route, k, tag)
        else:
            b = route["base"]
            if b.startswith("ISO9660-"):
                bid = b
                if cid == "ISO9660-RRATTR-019":
                    src, rc, err, cmd = build(cid, base_of(route, cid), k, tag + ".base")
                else:
                    r0 = recs[bid]["build"]
                    r0 = (r0 if isinstance(r0, list) else [r0])
                    r0 = next(x for x in r0 if x["by"] == "writer") if any(x["by"] == "writer" for x in r0) else r0[0]
                    if r0["by"] == "writer":
                        src, rc, err, cmd = build(bid, r0, 0, tag + ".base")
                    else:           # only the image the base itself starts from
                        src, rc, err, cmd = build(bid, base_of(r0, bid), 0, tag + ".base")
            else:
                src, rc, err, cmd = build(cid, base_of(route, cid), k, tag + ".base")
            img = f"{work}/{tag}.iso"
            if rc == 0:
                try:
                    isoparse.apply(src, img, route["edits"])
                except Exception as e:
                    return route.get("writer", "field-edit"), rc, "no-edit", f"{type(e).__name__}: {e}"[:200], cmd
            cmd = "EDIT of: " + cmd
        if rc != 0 or not os.path.exists(img):
            return route.get("writer", "field-edit"), rc, "refused", err, cmd
        try:
            bad = (CHECK_AT.get((cid, k)) or CHECKS[cid])(isoparse.Iso(img))
        except Exception as e:
            bad = [f"{type(e).__name__}: {e}"]
        return route.get("writer", "field-edit"), rc, "wrong" if bad else "ok", "; ".join(bad)[:300] or err, cmd

    for cid, r in sorted(recs.items()):
        if only and cid not in only:
            continue
        for k, route in enumerate(r["build"] if isinstance(r["build"], list) else [r["build"]]):
            try:
                row = run(cid, k, route)
            except Exception as e:
                row = (route.get("writer", "field-edit"), "-", "not-run", f"{type(e).__name__}: {e}"[:200], "")
            count[row[2]] += 1
            rows.append((r["id"], k) + row)
    with open(os.path.join(a.out, "results.tsv"), "w", encoding="utf-8", errors="replace") as h:
        h.write("id\troute\twriter\texit\tcheck\tmessage\tcommand\n")
        for x in rows:
            h.write("\t".join(str(v).replace("\t", " ").replace("\n", " ") for v in x) + "\n")
    print(" ".join(f"{k}={v}" for k, v in sorted(count.items())), f"routes={len(rows)}")


if __name__ == "__main__":
    main()
