#!/usr/bin/env python3
"""constants.py - on-disk constants (magics, versions, flag bits, enum values) of the LVM2 stack -> TSV (anchor list "constants").

Run:    python -I constants.py --out constants.tsv [--src-root DIR] [--at-tag linux=v3.16,lvm2=TAG,tpt=TAG]
        Pinned: lvm2 v2_03_44 (groups unprefixed), linux v7.3 (`linux:` groups), thin-provisioning-tools v1.3.5 (`tpt:`).
        --at-tag reads another release: <src-root>/<name>/<tag> if cached, else `git -C <checkout> show <tag>:<path>`.
        Refs then carry @TAG. A file whose REQUIRED_FROM tag is later than the tag run gives one "not present at <tag>" row;
        a file absent at or after its tag exits non-zero.
Needs:  Python 3.8+, stdlib only; git for older tags. src-root defaults to $CORPUS_SRC or ~/.cache/corpus-src.
Output: TSV item/group/value/key/ref/how/notes (key=item|group|value, unique). value = the number in decimal (the defining
        expression and hex form in notes) or, when not reducible, the expression text (notes `unresolved`).
Method: text scan (comments stripped, continuations joined): object-like #define, enum members (implicit counters kept),
        Rust `const NAME: T = expr;`. Expressions are reduced by a small safe evaluator over the symbols of the same tree
        (fixed point over all files). Self-check: a second, line-based scan counts defines / enum members / consts per file
        and must equal pass 1 (before de-duplication); exit 1 on mismatch.
Exit:   0 ok; 1 missing file or self-check mismatch.
"""
import argparse, os, re, subprocess, sys

# (tree, path, default group, REQUIRED_FROM tag or None)
FILES = [
 ("lvm2", "lib/label/label.h", "label", None),
 ("lvm2", "lib/format_text/layout.h", "mda", None),
 ("lvm2", "lib/format_text/format-text.h", "mda", None),
 ("lvm2", "lib/format_text/format-text.c", "mda", None),
 ("lvm2", "lib/format_text/text_label.c", "pv-header-ext", None),
 ("lvm2", "lib/metadata/metadata-exported.h", "vg-lv-status", None),
 ("linux", "drivers/md/dm-thin-metadata.c", "thin-metadata", "v3.2"),
 ("linux", "drivers/md/dm-thin-metadata.h", "thin-metadata", "v3.2"),
 ("linux", "drivers/md/persistent-data/dm-space-map-common.h", "persistent-data", "v3.1"),
 ("linux", "drivers/md/persistent-data/dm-space-map-common.c", "persistent-data", "v3.1"),
 ("linux", "drivers/md/persistent-data/dm-space-map-metadata.c", "persistent-data", "v3.1"),
 ("linux", "drivers/md/persistent-data/dm-space-map-disk.c", "persistent-data", "v3.1"),
 ("linux", "drivers/md/persistent-data/dm-btree.c", "persistent-data", "v3.1"),
 ("linux", "drivers/md/persistent-data/dm-btree.h", "persistent-data", "v3.1"),
 ("linux", "drivers/md/persistent-data/dm-btree-internal.h", "persistent-data", "v3.1"),
 ("linux", "drivers/md/persistent-data/dm-array.c", "persistent-data", "v3.1"),
 ("linux", "drivers/md/persistent-data/dm-bitset.c", "persistent-data", "v3.1"),
 ("linux", "drivers/md/persistent-data/dm-block-manager.c", "persistent-data", "v3.1"),
 ("linux", "drivers/md/persistent-data/dm-transaction-manager.c", "persistent-data", "v3.1"),
 ("linux", "drivers/md/dm-cache-metadata.c", "cache-metadata", "v3.9"),
 ("linux", "drivers/md/dm-cache-metadata.h", "cache-metadata", "v3.9"),
 ("linux", "drivers/md/dm-cache-block-types.h", "cache-metadata", "v3.9"),
 ("linux", "drivers/md/dm-writecache.c", "writecache", "v4.18"),
 ("linux", "drivers/md/dm-integrity.c", "integrity", "v4.12"),
 ("linux", "drivers/md/dm-raid.c", "raid-target", "v3.1"),
 ("linux", "drivers/md/md-bitmap.h", "md-bitmap", "v5.15"),
 ("linux", "include/uapi/linux/raid/md_p.h", "md-super", "v3.16"),
 ("linux", "drivers/md/raid5.h", "raid-layout", "v2.6.30"),
 ("linux", "drivers/md/dm-log.c", "mirror-log", "v2.6.28"),
 ("linux", "drivers/md/dm-snap-persistent.c", "snapshot-store", "v2.6.30"),
 ("linux", "drivers/md/dm-exception-store.h", "snapshot-store", "v2.6.30"),
 ("linux", "drivers/md/dm-vdo/encodings.h", "vdo", "v6.9"),
 ("linux", "drivers/md/dm-vdo/encodings.c", "vdo", "v6.9"),
 ("linux", "drivers/md/dm-vdo/types.h", "vdo", "v6.9"),
 ("linux", "drivers/md/dm-vdo/constants.h", "vdo", "v6.9"),
 ("linux", "drivers/md/dm-vdo/admin-state.h", "vdo", "v6.9"),
 ("linux", "drivers/md/dm-vdo/recovery-journal.h", "vdo", "v6.9"),
 ("linux", "drivers/md/dm-vdo/slab-depot.h", "vdo", "v6.9"),
 ("linux", "drivers/md/dm-vdo/block-map.h", "vdo", "v6.9"),
 ("linux", "drivers/md/dm-vdo/indexer/index-layout.c", "vdo-uds", "v6.9"),
 ("linux", "drivers/md/dm-vdo/indexer/geometry.h", "vdo-uds", "v6.9"),
 ("linux", "drivers/md/dm-vdo/indexer/config.c", "vdo-uds", "v6.9"),
 ("linux", "drivers/md/dm-vdo/indexer/volume.c", "vdo-uds", "v6.9"),
 ("linux", "drivers/md/dm-vdo/indexer/volume-index.c", "vdo-uds", "v6.9"),
 ("linux", "drivers/md/dm-vdo/indexer/delta-index.c", "vdo-uds", "v6.9"),
 ("linux", "drivers/md/dm-vdo/indexer/open-chapter.c", "vdo-uds", "v6.9"),
 ("linux", "drivers/md/dm-vdo/indexer/index-page-map.c", "vdo-uds", "v6.9"),
]
# files that moved: (older path, newer path, tag of the move). Before the tag the old path is read, from it the new one.
MOVED = {
 "drivers/md/md-bitmap.h": ("drivers/md/bitmap.h", "v5.15"),
 "include/uapi/linux/raid/md_p.h": ("include/linux/raid/md_p.h", "v3.7"),
}
# (tree, file basename, name regex, group): first match wins, else the file's default group
PREFIX = [
 ("linux", "dm-raid.c", r"CTR_FLAGS?_.*", "raid-ctr-flag"),
 ("linux", "dm-raid.c", r"FEATURE_.*|DM_RAID_.*", "raid-feature"),
 ("linux", "md_p.h", r"MD_FEATURE_.*", "md-feature"),
 ("linux", "md_p.h", r"BITMAP_.*", "md-bitmap-sb"),
 ("linux", "md_p.h", r"PPL_.*", "md-ppl"),
 ("linux", "md_p.h", r"MD_DISK_.*", "md-disk-state"),
 ("linux", "md_p.h", r"MD_SB_.*|MD_.*", "md-sb"),
 ("linux", "md-bitmap.h", r"BITMAP_.*", "md-bitmap-sb"),
 ("linux", "bitmap.h", r"BITMAP_.*", "md-bitmap-sb"),
 ("linux", "raid5.h", r"ALGORITHM_.*", "raid-layout"),
 ("linux", "dm-thin-metadata.c", r".*(MAGIC|VERSION|CSUM|XOR|SUPERBLOCK).*|THIN_.*", "thin-sb"),
 ("linux", "dm-cache-metadata.c", r".*(MAGIC|VERSION|CSUM|XOR|SUPERBLOCK|FLAGS?).*", "cache-sb"),
 ("linux", "dm-cache-metadata.h", r".*", "cache-features"),
 ("linux", "dm-writecache.c", r".*(MAGIC|VERSION|SUPERBLOCK|SB_|ENTRY|SEQ|FLAG).*", "writecache-sb"),
 ("linux", "dm-integrity.c", r".*(SB_|SUPERBLOCK|MAGIC|VERSION|FLAG|JOURNAL|TAG).*", "integrity-sb"),
 ("linux", "dm-log.c", r".*", "mirror-log-disk"),
 ("linux", "dm-snap-persistent.c", r".*", "snapshot-disk"),
 ("linux", "dm-exception-store.h", r".*", "snapshot-store"),
 ("linux", "admin-state.h", r".*", "vdo-state"),
 ("linux", "recovery-journal.h", r".*", "vdo-journal"),
 ("linux", "encodings.h", r".*", "vdo-encoding"),
 ("linux", "encodings.c", r".*", "vdo-encoding"),
 ("lvm2", "layout.h", r".*", "mda"),
 ("lvm2", "metadata-exported.h", r".*", "vg-lv-status"),
]


def group_of(tree, path, name, default):
    base = path.rsplit("/", 1)[-1]
    for t, b, rx, g in PREFIX:
        if t == tree and b == base and re.fullmatch(rx, name):
            return g
    return default


def tkey(t):
    return [int(x) for x in re.findall(r"\d+", t)]


def at_least(tag, req):
    if req is None or not re.match(r"v\d", tag):
        return True
    return tkey(tag) >= tkey(req)


class Src:
    def __init__(self, root, name, tag):
        self.name, self.tag, self.git = name, tag, None
        self.dir = os.path.join(root, name, tag)
        d = os.path.join(root, name)
        for c in sorted(os.listdir(d)) if os.path.isdir(d) else []:
            if os.path.exists(os.path.join(d, c, ".git")):
                self.git = os.path.join(d, c)
                break
        if self.git is None and os.path.exists(os.path.join(d, ".git")):
            self.git = d
        if self.git is None and not os.path.isdir(self.dir):
            sys.exit("no source tree for %s %s under %s" % (name, tag, root))

    def read(self, path):
        p = os.path.join(self.dir, path)
        if os.path.isfile(p):
            with open(p, "r", encoding="utf-8", errors="replace") as f:
                return f.read()
        if self.git is None:
            return None
        r = subprocess.run(["git", "-C", self.git, "show", "%s:%s" % (self.tag, path)], capture_output=True, timeout=60)
        return r.stdout.decode("utf-8", "replace") if r.returncode == 0 else None

    def list_rs(self, d):
        if os.path.isdir(os.path.join(self.dir, d)):
            out = []
            for dp, _, fs in os.walk(os.path.join(self.dir, d)):
                out += [os.path.relpath(os.path.join(dp, f), self.dir).replace(os.sep, "/") for f in fs if f.endswith(".rs")]
            return sorted(out)
        r = subprocess.run(["git", "-C", self.git, "ls-tree", "-r", "--name-only", self.tag, d], capture_output=True, timeout=60)
        return sorted(p for p in r.stdout.decode().split() if p.endswith(".rs"))


def strip_comments(t):
    t = re.sub(r"/\*.*?\*/", lambda m: "\n" * m.group(0).count("\n"), t, flags=re.S)
    return re.sub(r"//[^\n]*", "", t)


def join_cont(t):
    lines = t.split("\n")
    out, i = [], 0
    while i < len(lines):
        ln, s = i + 1, lines[i]
        while s.endswith("\\") and i + 1 < len(lines):
            i += 1
            s = s[:-1] + " " + lines[i]
        out.append((ln, s))
        i += 1
    return out


TOK = re.compile(r"\s*(0[xX][0-9a-fA-F]+|0[0-7]+|\d+|[A-Za-z_]\w*|<<|>>|[-+*/%()|&^~]|\S)")
CAST = re.compile(r"\((?:[a-z_0-9]+_t|unsigned(?: long| int)?|u?int(?:8|16|32|64)_t|__u(?:8|16|32|64)|__le(?:16|32|64)|u(?:8|16|32|64)|sector_t|size_t|long|int)\)")


def evaluate(expr, syms):
    e = expr.strip()
    e = re.sub(r"\b(0[xX][0-9a-fA-F]+|\d+)(?:[uU][lL]{0,2}|[lL]{1,2}[uU]?|u(?:8|16|32|64|size)|i(?:8|16|32|64|size))\b", r"\1", e)
    e = re.sub(r"UINT(?:8|16|32|64)_C\(", "(", e)
    e = CAST.sub("", e)
    e = re.sub(r"\bBIT(?:_ULL)?\(", "1<<(", e)
    e = re.sub(r"\bSZ_(\d+)([KM])\b", lambda m: str(int(m.group(1)) * (1024 if m.group(2) == "K" else 1048576)), e)
    e = re.sub(r"\b0o([0-7]+)\b", lambda m: str(int(m.group(1), 8)), e)
    e = re.sub(r"(?<![\w])(0[xX][0-9a-fA-F_]+|\d[\d_]*)(?![\w])", lambda m: m.group(1).replace("_", ""), e)
    e = re.sub(r"\bu(?:8|16|32|64|size)::MAX\b", "0xffffffffffffffff", e)
    e = re.sub(r"\bas\s+(?:u8|u16|u32|u64|usize|i32|i64)\b", "", e)
    e = re.sub(r"\bb?'(\\.|[^'])'", lambda m: str(ord(m.group(1)[-1]) if m.group(1)[0] != "\\" else {"n": 10, "0": 0, "t": 9}.get(m.group(1)[1], 0)), e)
    out, pos = [], 0
    while pos < len(e):
        m = TOK.match(e, pos)
        if not m:
            return None
        pos = m.end()
        t = m.group(1)
        if re.fullmatch(r"[A-Za-z_]\w*", t):
            if not isinstance(syms.get(t), int):
                return None
            out.append(str(syms[t]))
        elif re.fullmatch(r"0[0-7]+", t):
            out.append("0o" + t[1:])
        elif t == "/":
            out.append("//")
        elif re.fullmatch(r"[-+*()|&^~%]|<<|>>|0[xX][0-9a-fA-F]+|\d+", t):
            out.append(t)
        else:
            return None
    try:
        v = eval(" ".join(out), {"__builtins__": {}}, {})
    except Exception:
        return None
    return v if isinstance(v, int) else None


DEF_RE = re.compile(r"^\s*#\s*define\s+([A-Za-z_]\w*)(?!\w|\()\s+(.+?)\s*$")
CONST_RE = re.compile(r"^\s*(?:pub(?:\([a-z]+\))?\s+)?(?:const|static)\s+([A-Z][A-Z0-9_]*)\s*:\s*([^=]+?)\s*=\s*(.+?)\s*;\s*$")


def scan_c(text):
    """-> [(line, kind, name, expr, block)] kind define|enum"""
    body = strip_comments(text)
    rows = []
    for ln, s in join_cont(body):
        m = DEF_RE.match(s)
        if m:
            rows.append((ln, "define", m.group(1), m.group(2), 0))
    blk = 0
    for m in re.finditer(r"\benum\b\s*(?:[A-Za-z_]\w*)?\s*\{", body):
        blk += 1
        i = m.end()
        depth, j = 1, i
        while j < len(body) and depth:
            depth += {"{": 1, "}": -1}.get(body[j], 0)
            j += 1
        inner = "\n".join("" if l.lstrip().startswith("#") else l for l in body[i:j - 1].split("\n"))
        base = body.count("\n", 0, i) + 1
        parts, d, cur, start = [], 0, "", 0
        for k, ch in enumerate(inner):
            if ch in "({":
                d += 1
            if ch in ")}":
                d -= 1
            if ch == "," and d == 0:
                parts.append((cur, start))
                cur, start = "", k + 1
            else:
                cur += ch
        parts.append((cur, start))
        for p, st in parts:
            pm = re.match(r"\s*([A-Za-z_]\w*)\s*(?:=\s*(.+?))?\s*$", p, re.S)
            if p.strip() and pm:
                lead = len(p) - len(p.lstrip())
                ln = base + inner[:st + lead].count("\n")
                rows.append((ln, "enum", pm.group(1), " ".join(pm.group(2).split()) if pm.group(2) else None, blk))
    return rows


def scan_rs(text):
    rows = []
    for ln, s in enumerate(strip_comments(text).split("\n"), 1):
        m = CONST_RE.match(s)
        if m:
            rows.append((ln, "const", m.group(1), m.group(3), 0))
    return rows


def check_c(text):
    """independent line-based count -> (defines, enum members)"""
    nd = ne = 0
    incom = inenum = cont = False
    depth = d = 0
    expect = True
    for raw in text.split("\n"):
        res, k = "", 0
        while k < len(raw):
            if incom:
                q = raw.find("*/", k)
                if q < 0:
                    k = len(raw)
                else:
                    incom, k = False, q + 2
            elif raw.startswith("/*", k):
                incom, k = True, k + 2
            elif raw.startswith("//", k):
                break
            else:
                res += raw[k]
                k += 1
        if cont:
            cont = res.rstrip().endswith("\\")
            continue
        if res.lstrip().startswith("#"):
            if re.match(r"\s*#\s*define\s+\w+(?!\w|\()\s+\S", res) and not re.match(r"\s*#\s*define\s+\w+\(", res):
                nd += 1
            cont = res.rstrip().endswith("\\")
            continue
        if not inenum and re.search(r"\benum\b\s*\w*\s*\{", res):
            inenum, depth, d, expect = True, 0, 0, True
            res = res[res.index("{"):]
        if inenum:
            for idx, ch in enumerate(res):
                if ch == "{":
                    depth += 1
                    if depth == 1:
                        continue
                elif ch == "}":
                    depth -= 1
                    if depth == 0:
                        inenum = False
                        break
                if ch == "(":
                    d += 1
                elif ch == ")":
                    d -= 1
                elif ch == "," and d == 0:
                    expect = True
                elif expect and (ch.isalpha() or ch == "_"):
                    ne += 1
                    expect = False
                elif expect and not ch.isspace():
                    expect = False
    return nd, ne


def check_rs(text):
    n, incom = 0, False
    for raw in text.split("\n"):
        if incom:
            incom = "*/" not in raw
            continue
        if raw.lstrip().startswith("/*") and "*/" not in raw:
            incom = True
            continue
        s = raw.split("//")[0]
        if re.match(r"\s*(pub(\([a-z]+\))?\s+)?(const|static)\s+[A-Z][A-Z0-9_]*\s*:.*=.*;\s*$", s):
            n += 1
    return n


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src-root", default=os.environ.get("CORPUS_SRC") or os.path.expanduser("~/.cache/corpus-src"))
    ap.add_argument("--out", required=True)
    ap.add_argument("--at-tag", default="")
    a = ap.parse_args()
    tags = {"lvm2": "v2_03_44", "linux": "v7.3", "tpt": "v1.3.5"}
    override = {}
    for kv in filter(None, a.at_tag.split(",")):
        k, v = kv.split("=")
        if k not in tags:
            sys.exit("unknown tree " + k)
        override[k] = v
        tags[k] = v
    names = {"lvm2": "lvm2", "linux": "linux", "tpt": "thin-provisioning-tools"}
    srcs = {k: Src(a.src_root, names[k], tags[k]) for k in tags}
    work = [(t, p, g, r) for t, p, g, r in FILES]
    for p in srcs["tpt"].list_rs("src/"):
        work.append(("tpt", p, "tpt", None))
    if not any(w[0] == "tpt" for w in work):
        sys.exit("no tpt .rs files at " + tags["tpt"])
    raw, chk, special, fails = [], [], [], []
    for tree, path, grp, req in work:
        tag = tags[tree]
        rpath = path
        if path in MOVED and tree == "linux":
            old, mv = MOVED[path]
            if not at_least(tag, mv):
                rpath = old
        txt = srcs[tree].read(rpath)
        if txt is None:
            if req and not at_least(tag, req):
                special.append([path.rsplit("/", 1)[-1], grp if tree == "lvm2" else "%s:%s" % (tree, grp), "not present at %s" % tag, "",
                                "%s:%s@%s" % (tree, path, tag), "table", "REQUIRED_FROM %s" % req])
                continue
            fails.append("missing %s:%s at %s" % (tree, rpath, tag))
            continue
        if tree == "tpt":
            rs = scan_rs(txt)
            chk.append((tree, rpath, len(rs), check_rs(txt), "const"))
            raw += [(tree, rpath, grp) + r for r in rs]
        else:
            cs = scan_c(txt)
            nd, ne = check_c(txt)
            chk.append((tree, rpath, sum(r[1] == "define" for r in cs), nd, "define"))
            chk.append((tree, rpath, sum(r[1] == "enum" for r in cs), ne, "enum"))
            raw += [(tree, rpath, grp) + r for r in cs]
    # raw item: (tree, path, grp, ln, kind, name, expr, blk)
    syms = {"lvm2": {"SECTOR_SHIFT": 9, "SECTOR_SIZE": 512, "UINT32_MAX": 4294967295, "UINT_MAX": 4294967295}, "linux": {"PAGE_SIZE": 4096, "SECTOR_SHIFT": 9, "BITS_PER_BYTE": 8, "U16_MAX": 65535}, "tpt": {}}
    vals = {}
    for _ in range(10):
        changed = False
        prev, counter = None, 0
        for idx, (tree, path, grp, ln, kind, nm, ex, blk) in enumerate(raw):
            if kind == "enum":
                if prev != (path, blk):
                    prev, counter = (path, blk), 0
                if ex is not None:
                    counter = evaluate(ex, syms[tree])
                v = counter
                counter = v + 1 if v is not None else None
            else:
                v = evaluate(ex, syms[tree])
            if v is not None and vals.get(idx) != v:
                vals[idx] = v
                syms[tree][nm] = v
                changed = True
        if not changed:
            break
    seen, out = {}, []
    for idx, (tree, path, grp, ln, kind, nm, ex, blk) in enumerate(raw):
        g = group_of(tree, path, nm, grp)
        gp = g if tree == "lvm2" else "%s:%s" % (tree, g)
        v = vals.get(idx)
        notes = []
        if v is None:
            val = (ex or "").strip()
            notes.append(("string: " if val.startswith('"') else "unresolved: ") + val if val else "unresolved enum member")
            if val.startswith('"'):
                try:
                    bs = re.sub(r"\([0-7]{1,3})", lambda m: chr(int(m.group(1), 8)), val.strip('"'))
                    notes.append("string bytes %s" % bs.encode("latin-1").hex())
                except Exception:
                    pass
        else:
            val = str(v)
            if ex is not None and ex.strip() != val:
                notes.append("expr: %s" % ex.strip()[:90])
            if v > 0xffff or (ex and re.search(r"0[xX]", ex)):
                notes.append("hex 0x%x" % (v & 0xffffffffffffffff))
        ref = "%s:%s:%d" % (tree, path, ln) + ("@" + override[tree] if tree in override else "")
        key = "%s|%s|%s" % (nm, gp, val)
        if key in seen:
            r = seen[key]
            r[6] = (r[6] + "; " if r[6] else "") + "also %d" % ln if r[6].count("also") < 3 else r[6]
            continue
        row = [nm, gp, val, key, ref, "enum" if kind == "enum" else kind, "; ".join(notes)]
        seen[key] = row
        out.append(row)
    for r in special:
        r[3] = "%s|%s|%s" % (r[0], r[1], r[2])
        out.append(r)
    out.sort(key=lambda r: (r[1], r[4]))
    with open(a.out, "w", encoding="utf-8", newline="\n") as f:
        f.write("item\tgroup\tvalue\tkey\tref\thow\tnotes\n")
        for r in out:
            f.write("\t".join(x.replace("\t", " ") for x in r) + "\n")
    tot = {}
    for c in chk:
        t = tot.setdefault(c[4], [0, 0])
        t[0] += c[2]
        t[1] += c[3]
    bad = [c for c in chk if c[2] != c[3]]
    print("rows %d (raw %d, unresolved %d); self-check pass1/pass2: %s -> %s" % (
        len(out), len(raw), sum("unresolved" in r[6] for r in out),
        ", ".join("%s %d/%d" % (k, v[0], v[1]) for k, v in sorted(tot.items())), "MISMATCH" if bad else "agree"))
    for c in bad:
        print("SELFCHECK MISMATCH %s:%s %s pass1=%d pass2=%d" % (c[0], c[1], c[4], c[2], c[3]), file=sys.stderr)
    for f_ in fails:
        print("FAIL", f_, file=sys.stderr)
    sys.exit(1 if (bad or fails) else 0)


main()
