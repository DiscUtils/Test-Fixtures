#!/usr/bin/env python3
"""Anchor list: fields of the on-disk structs of the XFS driver (linux fs/xfs) and xfsprogs.

Writes a TSV (columns: item group value key ref how notes; key = item|group|value). One row per leaf
field; value is OFFSET:SIZE in bytes from the outermost struct; union members and nested members get
dotted paths; an array is one row (element count in notes); a flexible array has SIZE 0; a bit-field
has the byte offset/size of its storage unit and says so in notes. Groups of xfsprogs rows start with
"xfsprogs:" (only structs that the linux set does not define).

Run (Git Bash):
    ~/.venvs/corpus/Scripts/python.exe -I struct_fields.py --out struct-fields.tsv \
        [--at-tag linux=v2.6.28,xfsprogs=v1.1.0] [--self-check self-check.txt]
Needs: Python 3 with the `libclang` package, git on PATH, git checkouts under --src-root
(default $CORPUS_SRC or ~/.cache/corpus-src) that have the tags. Files are taken from the tags with
`git archive` into a temp dir. Exit 0 ok, 2 on any failure (missing required input, a struct with a
diagnostic inside it, unresolved type, parse failure/timeout). Self-check: xfs_ondisk.h asserts
(XFS_CHECK_STRUCT_SIZE / XFS_CHECK_OFFSET / XFS_CHECK_SB_OFFSET) against the extracted rows, plus a
second text count of struct definitions.
"""
import argparse, concurrent.futures as cf, io, json, os, re, shutil, subprocess, sys, tarfile, tempfile

FILE_LIMIT = 90
PRELUDE = """\
typedef signed char __s8; typedef unsigned char __u8;
typedef short __s16; typedef unsigned short __u16;
typedef int __s32; typedef unsigned int __u32;
typedef long long __s64; typedef unsigned long long __u64;
typedef __u16 __le16; typedef __u32 __le32; typedef __u64 __le64;
typedef __u16 __be16; typedef __u32 __be32; typedef __u64 __be64;
typedef __u8 u8; typedef __u16 u16; typedef __u32 u32; typedef __u64 u64;
typedef __s8 s8; typedef __s16 s16; typedef __s32 s32; typedef __s64 s64;
typedef __u8 uint8_t; typedef __u16 uint16_t; typedef __u32 uint32_t; typedef __u64 uint64_t;
typedef __s8 int8_t; typedef __s16 int16_t; typedef __s32 int32_t; typedef __s64 int64_t;
typedef __u8 __uint8_t; typedef __u16 __uint16_t; typedef __u32 __uint32_t; typedef __u64 __uint64_t;
typedef __s8 __int8_t; typedef __s16 __int16_t; typedef __s32 __int32_t; typedef __s64 __int64_t;
typedef unsigned long size_t; typedef long ssize_t; typedef long long loff_t; typedef long long off_t;
typedef unsigned char uchar; typedef unsigned int uint; typedef unsigned short ushort; typedef unsigned long ulong;
typedef unsigned char uuid_t[16];
typedef __u16 umode_t;
typedef unsigned int uid_t; typedef unsigned int gid_t; typedef unsigned int prid_t;
typedef __s64 xfs_off_t; typedef __s64 xfs_fsize_t; typedef __u64 xfs_rfsblock_t; typedef __u64 xfs_rtblock_t;
typedef __u32 xfs_dqid_t; typedef __u64 xfs_ino_t; typedef __u32 xfs_agblock_t; typedef __u32 xfs_agino_t;
typedef __u32 xfs_extlen_t; typedef __u32 xfs_agnumber_t; typedef __s32 xfs_extnum_t; typedef __s16 xfs_aextnum_t;
typedef __u64 xfs_fsblock_t; typedef __u64 xfs_filblks_t; typedef __u64 xfs_fileoff_t; typedef __u64 xfs_lsn_t;
typedef __s64 xfs_daddr_t; typedef __u64 xfs_rtxnum_t; typedef __u32 xfs_rtxlen_t; typedef __u32 xfs_rgnumber_t;
typedef __u32 xfs_rgblock_t; typedef __u32 xfs_nlink_t; typedef __u64 xfs_dfsbno_t; typedef __u64 xfs_dfiloff_t;
typedef __u32 xfs_dahash_t; typedef __u32 xfs_dablk_t; typedef __u32 xfs_dir2_dataptr_t; typedef __u16 xfs_dir2_data_off_t;
typedef __u32 xfs_dir2_db_t;
#ifndef OLD_SF_OFF
typedef __u16 xfs_dir2_sf_off_t;
#endif
typedef __u32 xfs_ino_t_dummy; typedef __u64 xfs_dtime_t_dummy;
typedef __s64 xfs_lsn_signed_t; typedef __u64 xfs_dfsbno_dummy; typedef __u64 xfs_drfsbno_t; typedef __u64 xfs_drtbno_t;
typedef __u32 xfs_dqid_dummy; typedef long long xfs_lsn_dummy; typedef __s32 xfs_tid_t; typedef __u32 xfs_prid_t;
typedef __u8 xfs_exntst_dummy; typedef __s32 xfs_exntst_t; typedef __u64 xfs_agino_dummy; typedef __u16 xfs_dir2_off_dummy;
typedef __u64 xfs_dir2_off_t; typedef __u32 xfs_rtbxlen_t; typedef __u32 xfs_aoff_t; typedef __s32 xfs_dir2_aoff_dummy;
typedef __u16 xfs_dir2_aoff_t; typedef __u64 xfs_fsize_dummy;
typedef __u8 u_int8_t; typedef __u16 u_int16_t; typedef __u32 u_int32_t; typedef __u64 u_int64_t;
#ifndef __arch_pack
#define __arch_pack
#endif
typedef unsigned int xfs_dev_t;
#define NBBY 8
#define BBSHIFT 9
#define BBSIZE 512
#define XFS_MAX_BLOCKSIZE 65536
#define XFS_MIN_BLOCKSIZE 512
#define __packed __attribute__((packed))
#define __bitwise
#define __force
#define __user
#define __nonstring
#define __counted_by(x)
#define __attribute_const__
#define __KERNEL__ 1
"""


class Fail(Exception):
    pass


def die(msg):
    sys.stderr.write("struct_fields: FAIL: %s\n" % msg)
    sys.exit(2)


def find_repo(root, name, tag):
    base = os.path.join(root, name)
    names = [tag] + (sorted(os.listdir(base)) if os.path.isdir(base) else [])
    for d in names:
        g = os.path.join(base, d)
        if os.path.exists(os.path.join(g, ".git")) and subprocess.run(
                ["git", "-C", g, "rev-parse", "-q", "--verify", tag + "^{commit}"], capture_output=True).returncode == 0:
            return g
    raise Fail("no git checkout of %s under %s has tag %s" % (name, root, tag))


def git_out(repo, *args):
    r = subprocess.run(["git", "-C", repo] + list(args), capture_output=True, text=True)
    if r.returncode:
        raise Fail("git %s failed: %s" % (" ".join(args), r.stderr[:200]))
    return r.stdout


def extract(repo, tag, paths, dest):
    for p in paths:
        r = subprocess.run(["git", "-C", repo, "archive", tag, "--", p], capture_output=True)
        if r.returncode:
            if not git_out(repo, "ls-tree", "--name-only", tag, "--", p).strip():
                continue  # path absent at this tag
            # archive fails on a partial clone; copy the checked-out files if the checkout is at the tag
            head = git_out(repo, "rev-parse", "HEAD").strip()
            src = os.path.join(repo, p)
            if head != git_out(repo, "rev-parse", tag + "^{commit}").strip() or not os.path.isdir(src):
                raise Fail("cannot read %s at %s: %s" % (p, tag, r.stderr.decode("utf-8", "replace")[:200]))
            shutil.copytree(src, os.path.join(dest, p), dirs_exist_ok=True)
            continue
        with tarfile.open(fileobj=io.BytesIO(r.stdout)) as t:
            t.extractall(dest)


# ---- worker ---------------------------------------------------------------------------------------
def worker(spec):
    import clang.cindex as ci
    args = ["-x", "c", "-std=gnu11", "-target", "x86_64-pc-linux-gnu", "-ferror-limit=0", "-w",
            "-nostdinc", "-include", spec["prelude"], "-I", spec["stub"]]
    for i in spec["incs"]:
        args += ["-I", i]
    if spec.get("old_sf_off"):
        args.append("-DOLD_SF_OFF")
    extra = ("xfs_dir_sf.h", "xfs_dir_leaf.h", "xfs_alloc_btree.h", "xfs_ialloc_btree.h", "xfs_dir2_leaf.h",
             "xfs_dir2_block.h") if spec.get("legacy") else ()
    for i in spec["incs"]:
        for fn in ("xfs_types.h", "xfs_inum.h", "xfs_bmap_btree.h", "xfs_btree.h", "xfs_ag.h", "xfs_da_btree.h", "xfs_dir2.h", "xfs_dir2_sf.h", "xfs_attr_sf.h", "xfs_dir2_data.h") + extra:
            if os.path.exists(os.path.join(i, fn)) and os.path.basename(spec["path"]) != fn:
                args += ["-include", os.path.join(i, fn)]
    tu = ci.Index.create().parse(spec["path"], args=args, options=ci.TranslationUnit.PARSE_SKIP_FUNCTION_BODIES)

    def real(p):
        return os.path.normcase(os.path.realpath(p))
    mainp = real(spec["path"])
    diags = [(real(d.location.file.name), d.location.line, d.spelling) for d in tu.diagnostics
             if d.severity >= 3 and d.location.file]
    structs, typedefs, seen = [], {}, set()
    K = ci.TypeKind

    def flatten(t, base, prefix, acc, anon):
        for f in t.get_fields():
            off = f.get_field_offsetof()
            if off < 0:
                raise Fail("no offset for %s.%s" % (prefix, f.spelling))
            ft = f.type
            canon = ft.get_canonical()
            size = ft.get_size()
            name = f.spelling
            if not name:
                anon[0] += 1
                name = "_anon%d" % anon[0]
            path = prefix + "." + name
            if ft.kind == K.INVALID or canon.kind == K.INVALID:
                raise Fail("unresolved type for %s" % path)
            decl = canon.get_declaration()
            if canon.kind == K.RECORD and decl.kind in (ci.CursorKind.STRUCT_DECL, ci.CursorKind.UNION_DECL):
                if not decl.is_definition():
                    raise Fail("incomplete type for %s" % path)
                flatten(canon, base + off, path, acc, anon)
                continue
            note = []
            if f.is_bitfield():
                w = f.get_bitfield_width()
                note.append("bit-field %d bits at bit %d of byte %d" % (w, (base + off) % 8, (base + off) // 8))
                size = max(1, (((base + off) % 8) + w + 7) // 8)
            if canon.kind == K.INCOMPLETEARRAY:
                size = 0
                note.append("flexible array")
            elif canon.kind == K.CONSTANTARRAY:
                et = canon.element_type
                note.append("array of %d x %d bytes (%s)" % (canon.element_count, et.get_size(), et.spelling))
            elif size < 0:
                raise Fail("no size for %s" % path)
            ptr = canon.kind == K.POINTER or (canon.kind in (K.CONSTANTARRAY, K.INCOMPLETEARRAY)
                                              and canon.element_type.get_canonical().kind == K.POINTER)
            acc.append({"path": path, "off": (base + off) // 8, "size": size, "type": ft.spelling, "ptr": ptr,
                        "note": "; ".join(note), "line": f.location.line})

    def record(c, name, kind):
        key = (name, c.location.line)
        if key in seen:
            return
        seen.add(key)
        ext = c.extent
        rec = {"name": name, "kind": kind, "line": c.location.line, "size": c.type.get_size(), "fields": [],
               "error": "", "diags": [d[2] for d in diags if d[0] == mainp and ext.start.line <= d[1] <= ext.end.line]}
        try:
            flatten(c.type, 0, name, rec["fields"], [0])
        except Fail as e:
            rec["error"] = str(e)
        structs.append(rec)

    def anonymous(nm):
        return (not nm) or "unnamed" in nm or "anonymous" in nm

    def walk(c):
        for ch in c.get_children():
            if not (ch.location.file and real(ch.location.file.name) == mainp):
                continue
            if ch.kind in (ci.CursorKind.STRUCT_DECL, ci.CursorKind.UNION_DECL) and ch.is_definition():
                if not anonymous(ch.spelling):
                    record(ch, ch.spelling, "union" if ch.kind == ci.CursorKind.UNION_DECL else "struct")
            elif ch.kind == ci.CursorKind.TYPEDEF_DECL:
                u = ch.underlying_typedef_type.get_canonical()
                sz = u.get_size()
                if sz >= 0:
                    typedefs[ch.spelling] = sz
                if u.kind == K.RECORD:
                    d = u.get_declaration()
                    if d.is_definition() and anonymous(d.spelling) and d.location.file \
                            and real(d.location.file.name) == mainp:
                        record(d, ch.spelling, "struct")
    walk(tu.cursor)
    json.dump({"structs": structs, "typedefs": typedefs, "ndiag": len(diags)}, sys.stdout)


def old_sf_off(files):
    return any(re.search(r"\}[^;{}]*\bxfs_dir2_sf_off_t\s*;", read(f)) for f in files if f.endswith(".h"))


def run_file(path, stub, prelude, incs, legacy=False, sfoff=False):
    spec = {"path": path, "stub": stub, "prelude": prelude, "incs": incs, "legacy": legacy, "old_sf_off": sfoff}
    try:
        r = subprocess.run([sys.executable, "-I", os.path.abspath(__file__), "--worker", json.dumps(spec)],
                           capture_output=True, text=True, timeout=FILE_LIMIT)
    except subprocess.TimeoutExpired:
        raise Fail("parse of %s exceeded %d s" % (path, FILE_LIMIT))
    if r.returncode:
        raise Fail("parse of %s failed: %s" % (path, (r.stderr or r.stdout).strip()[-500:]))
    return json.loads(r.stdout)


def make_stubs(tmp, tag, files):
    d = os.path.join(tmp, "stub-" + tag)
    os.makedirs(d, exist_ok=True)
    pat = re.compile(r'^\s*#\s*include\s*[<"]([^>"]+)[>"]', re.M)
    for f in files:
        base = os.path.dirname(f)
        for inc in pat.findall(read(f)):
            if os.path.exists(os.path.join(base, inc)):
                continue
            p = os.path.join(d, inc)
            if not os.path.exists(p):
                os.makedirs(os.path.dirname(p), exist_ok=True)
                open(p, "w").close()
    return d


def read(p):
    with open(p, encoding="utf-8", errors="replace", newline="") as f:
        return f.read()


FORMAT_HDRS = {'xfs_format.h', 'xfs_log_format.h', 'xfs_da_format.h'}
BE = re.compile(r"\b__(be|le)(16|32|64)\b")

# name -> tag from which it must exist (before it: one "absent" row)
LINUX_FILES = {"xfs_format.h": "v3.17", "xfs_da_format.h": "v3.17", "xfs_log_format.h": "v3.17",
               "xfs_ondisk.h": "v4.9", "xfs_fs.h": "v2.6.12-rc2"}
LINUX_STRUCTS = {"xfs_dsb": "v2.6.12-rc2", "xfs_agf": "v2.6.12-rc2", "xfs_agi": "v2.6.12-rc2",
                 "xfs_dinode": "v2.6.12-rc2", "xfs_btree_block": "v2.6.12-rc2", "xlog_rec_header": "v2.6.12-rc2",
                 "xfs_da_blkinfo": "v2.6.12-rc2"}


IN_CORE = set("""xfs_ail_ticket xfs_bstime xfs_btree_cur xfs_buf_log_item xfs_chash xfs_efd_log_item xfs_efi_log_item
xfs_ihash xfs_inode xfs_inode_log_item xfs_iomap xfs_mod_sb xfs_mount xfs_perag xfs_swapext xfs_trans
xlog_iclog_fields xlog_recover xlog_recover_item xlog_ticket
xfs_ail xfs_ail_cursor xfs_bmalloca xfs_buf xfs_buftarg xfs_cil xfs_cil_ctx xfs_dq_logitem xfs_dquot xfs_dquot_acct xfs_extent_busy
xfs_ioend xfs_log_item xfs_log_item_desc xfs_mru_cache xfs_qoff_logitem xfs_quotainfo xlog_grant_head xlog_in_core""".split())


def vkey(t):
    return ([int(x) for x in re.findall(r"\d+", t)] + [0, 0, 0, 0])[:4]


def tag_ge(a, b):
    return vkey(a) >= vkey(b)


def not_on_disk(row):
    """A row of an ioctl structure (xfs_fs.h), of an in-memory form (*_incore, xfs_owner_info), or of the xfs_metadump image format
    (a format that carries XFS, out of scope by conventions section 7): no reader of the filesystem meets it on disk."""
    return ("/xfs_fs.h:" in row[4] or row[1].endswith("_incore") or row[1] == "xfs_owner_info"
            or row[1].startswith("xfsprogs:") and ("metadump" in row[1] or "metablock" in row[1] or "meta_extent" in row[1]
                                                    or "mdrestore" in row[1]))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src-root", default=os.environ.get("CORPUS_SRC") or os.path.expanduser("~/.cache/corpus-src"))
    ap.add_argument("--out")
    ap.add_argument("--self-check")
    ap.add_argument("--at-tag", default="")
    ap.add_argument("--worker")
    ap.add_argument("--tmp", default=None)
    ap.add_argument("--jobs", type=int, default=6)
    a = ap.parse_args()
    if a.worker:
        worker(json.loads(a.worker))
        return
    if not a.out:
        die("--out required")
    tags = {"linux": "v7.3", "xfsprogs-dev": "v7.3.0"}
    for part in filter(None, a.at_tag.split(",")):
        n, _, t = part.partition("=")
        n = {"xfsprogs": "xfsprogs-dev"}.get(n, n)
        if n not in tags:
            die("unknown source %s" % n)
        tags[n] = t
    tmp = os.path.abspath(a.tmp or tempfile.mkdtemp(prefix="sf-"))
    os.makedirs(tmp, exist_ok=True)
    prelude = os.path.join(tmp, "prelude.h")
    with open(prelude, "w") as fh:
        fh.write(PRELUDE)
    rows, report, absent = [], [], []
    allsizes = {}
    lin_structs = {}
    try:
        lt = tags["linux"]
        repo = find_repo(a.src_root, "linux", lt)
        ldir = os.path.join(tmp, "linux-" + lt)
        os.makedirs(ldir, exist_ok=True)
        extract(repo, lt, ["fs/xfs"], ldir)
        xdir = os.path.join(ldir, "fs/xfs")
        if not os.path.isdir(xdir):
            raise Fail("fs/xfs missing at linux %s" % lt)
        sub = os.path.join(xdir, "libxfs")
        dirs = [sub, xdir] if os.path.isdir(sub) else [xdir]
        files = []
        for d in dirs:
            for f in sorted(os.listdir(d)):
                p = os.path.join(d, f)
                if os.path.isfile(p) and f.endswith((".h", ".c")):
                    files.append(p)
        hdrs = [f for f in files if f.endswith(".h")]
        for f, since in LINUX_FILES.items():
            if not any(os.path.basename(h) == f for h in hdrs):
                if tag_ge(lt, since):
                    raise Fail("missing expected file %s at linux %s (required from %s)" % (f, lt, since))
                absent.append(("linux", f, since))
        stub = make_stubs(tmp, "linux", hdrs)
        legacy = not any(BE.search(read(h)) for h in hdrs if os.path.basename(h) in ("xfs_sb.h", "xfs_format.h")) \
            or not any(os.path.basename(h) == "xfs_format.h" for h in hdrs)
        narrowed = [f for f in files if f.endswith(".h") or BE.search(read(f))]
        incs = dirs + [os.path.join(ldir, "include")]
        incs += [d for d in (os.path.join(xdir, x) for x in ("linux-2.6", "quota", "support")) if os.path.isdir(d)]
        sfoff = old_sf_off(hdrs)
        ondisk_text = ""
        for h in hdrs:
            if os.path.basename(h) == "xfs_ondisk.h":
                ondisk_text = read(h)
        ondisk_names = set(re.findall(r"XFS_CHECK_STRUCT_SIZE\(\s*(?:struct\s+)?(\w+)", ondisk_text))
        res = {}
        with cf.ThreadPoolExecutor(a.jobs) as ex:
            futs = {f: ex.submit(run_file, f, stub, prelude, incs, legacy, sfoff) for f in narrowed}
            for f, fu in futs.items():
                res[f] = fu.result()
        for f in narrowed:
            for t, s in res[f]["typedefs"].items():
                allsizes.setdefault(t, s)
            for rec in res[f]["structs"]:
                allsizes.setdefault(rec["name"], rec["size"])
                rec["file"] = f
                lin_structs.setdefault(rec["name"], []).append(rec)

        def accept(rec, f):
            if rec["error"] or rec["diags"] or not rec["fields"]:
                return False
            if any(x["ptr"] for x in rec["fields"]):
                return False
            if any(BE.search(x["type"]) for x in rec["fields"]) or rec["name"] in ondisk_names:
                return True
            if os.path.basename(f) in FORMAT_HDRS:
                return True
            return bool(legacy and f.endswith(".h") and re.match(r"(xfs|xlog)_", rec["name"]))
        fails = []
        lin_rows_for = {}
        for name, recs in sorted(lin_structs.items()):
            for rec in recs:
                if rec["error"] or rec["diags"]:
                    if any(BE.search(x["type"]) for x in rec["fields"]) or name in ondisk_names                             or os.path.basename(rec["file"]) in FORMAT_HDRS or (legacy and re.match(r"(xfs|xlog)_", name) and rec["file"].endswith(".h")):
                        fails.append("%s: %s %s" % (name, rec["error"], rec["diags"][:2]))
                    continue
                if accept(rec, rec["file"]):
                    lin_rows_for.setdefault(name, rec)
        if legacy and fails:
            core = [f for f in fails if f.split(":")[0] in IN_CORE]
            fails = [f for f in fails if f not in core]
            report.extend("left out (in-core or ioctl struct, unresolved in-core type): %s" % f for f in core)
        if fails:
            raise Fail("structs that did not parse cleanly:\n  " + "\n  ".join(fails))
        for name in LINUX_STRUCTS:
            if name not in lin_rows_for:
                if tag_ge(lt, LINUX_STRUCTS[name]):
                    why = [(r["error"], r["diags"][:2], len(r["fields"])) for r in lin_structs.get(name, [])]
                    raise Fail("expected struct %s not found at linux %s (%s)" % (name, lt, why))
                absent.append(("linux", name, LINUX_STRUCTS[name]))

        def lrel(f):
            return os.path.relpath(f, ldir).replace(os.sep, "/")
        dflt = {"linux": "v7.3", "xfsprogs": "v7.3.0"}

        def emit(group, rec, relfn, srcname, tag, extra=""):
            for fd in rec["fields"]:
                notes = fd["note"]
                if extra:
                    notes = (notes + "; " if notes else "") + extra
                val = "%d:%d" % (fd["off"], fd["size"])
                ref = "%s:%s:%d" % (srcname, relfn(rec["file"]), fd["line"])
                if tag != dflt[srcname]:
                    ref += "@" + tag
                rows.append([fd["path"], group, val, "%s|%s|%s" % (fd["path"], group, val), ref, "parsed", notes])
        for name, rec in sorted(lin_rows_for.items()):
            emit(name, rec, lrel, "linux", lt)

        # --- xfsprogs ---
        pt = tags["xfsprogs-dev"]
        prepo = find_repo(a.src_root, "xfsprogs-dev", pt)
        pdir = os.path.join(tmp, "xfsprogs-" + pt)
        os.makedirs(pdir, exist_ok=True)
        pdirs = ["include", "libxfs", "logprint", "db", "libxlog", "repair", "mdrestore", "copy", "libfrog"]
        extract(prepo, pt, pdirs, pdir)
        allp = []
        for d in pdirs:
            dd = os.path.join(pdir, d)
            if os.path.isdir(dd):
                for f in sorted(os.listdir(dd)):
                    p = os.path.join(dd, f)
                    if os.path.isfile(p) and f.endswith((".h", ".c")):
                        allp.append(p)
        plegacy = not any(BE.search(read(p)) for p in allp)
        pf = [p for p in allp if p.endswith(".h") or BE.search(read(p))]
        pstub = make_stubs(tmp, "xfsprogs", [p for p in pf if p.endswith(".h")])
        pincs = [d for d in (os.path.join(pdir, x) for x in ("include", "libxfs", "logprint", "db", "libxlog", "repair", "libfrog")) if os.path.isdir(d)]
        pres = {}
        sfoff_p = old_sf_off(pf)
        with cf.ThreadPoolExecutor(a.jobs) as ex:
            futs = {f: ex.submit(run_file, f, pstub, prelude, pincs, plegacy, sfoff_p) for f in pf}
            for f, fu in futs.items():
                try:
                    pres[f] = fu.result()
                except Fail as e:
                    report.append("xfsprogs file skipped after parse failure: %s" % str(e)[:300])
        seen_p = {}
        for f in pf:
            if f not in pres:
                continue
            for rec in pres[f]["structs"]:
                rec["file"] = f
                nm = rec["name"]
                if nm in lin_structs:
                    continue
                if rec["error"] or rec["diags"] or not rec["fields"] or any(x["ptr"] for x in rec["fields"]):
                    if pt != "v7.3.0" and (rec["error"] or rec["diags"]) and re.match(r"(xfs|xlog)_", nm):
                        report.append("left out (xfsprogs struct did not parse): %s: %s %s" % (nm, rec["error"], rec["diags"][:2]))
                    continue
                if any(BE.search(x["type"]) for x in rec["fields"]) or (plegacy and f.endswith(".h") and re.match(r"(xfs|xlog)_", nm)):
                    seen_p.setdefault(nm, rec)

        def prel(f):
            return os.path.relpath(f, pdir).replace(os.sep, "/")
        for nm, rec in sorted(seen_p.items()):
            note = "metadump wrapper header, not a filesystem structure" if "metadump" in rec["file"] else ""
            emit("xfsprogs:" + nm, rec, prel, "xfsprogs", pt, note)

        # --- self-check ---
        chk = []
        bad = 0
        byname = {}
        for r in rows:
            byname.setdefault(r[1], {})[r[0]] = tuple(int(x) for x in r[2].split(":"))
        nsize = noff = nskip = 0
        for n, s in re.findall(r"XFS_CHECK_STRUCT_SIZE\(\s*(?:struct\s+)?(\w+)\s*,\s*(\d+)\s*\)", ondisk_text):
            sz = allsizes.get(n)
            if sz is None:
                chk.append("SIZE not checkable (no struct/typedef parsed): %s" % n)
                nskip += 1
                continue
            nsize += 1
            if sz != int(s):
                bad += 1
                chk.append("SIZE DISAGREE %s: header %s extracted %d" % (n, s, sz))
        offs = re.findall(r"XFS_CHECK_OFFSET\(\s*(?:struct\s+)?(\w+)\s*,\s*([\w.\[\]]+)\s*,\s*(\d+)\s*\)", ondisk_text)
        offs += [("xfs_dsb", m, o) for m, o in re.findall(r"XFS_CHECK_SB_OFFSET\(\s*(\w+)\s*,\s*(\d+)\s*\)", ondisk_text)]
        for n, m, o in offs:
            if n not in byname:
                chk.append("OFFSET struct not in list (in-memory or not extracted): %s.%s" % (n, m))
                nskip += 1
                continue
            key = n + "." + m
            cand = byname[n].get(key)
            if cand is None:
                alt = [v for k, v in byname[n].items() if re.sub(r"\._anon\d+", "", k) == key]
                cand = alt[0] if alt else None
            if cand is None:
                # the member is itself a struct: take the first leaf below it
                alt = sorted(v for k, v in byname[n].items() if k.startswith(key + "."))
                cand = alt[0] if alt else None
            if cand is None:
                bad += 1
                chk.append("OFFSET member missing: %s.%s" % (n, m))
                continue
            noff += 1
            if cand[0] != int(o):
                bad += 1
                chk.append("OFFSET DISAGREE %s.%s: header %s extracted %d" % (n, m, o, cand[0]))
        textcount = 0
        for f in narrowed:
            for m in re.finditer(r"^\s*(?:typedef\s+)?(?:struct|union)\s+(\w+)\s*\{(.*?)^\s*\}", read(f), re.S | re.M):
                if BE.search(m.group(2)) or os.path.basename(f) in FORMAT_HDRS:
                    textcount += 1
        chk.insert(0, "linux %s: parsed files %d; structs extracted %d (text count of top-level struct/union definitions with __be/__le members: %d); "
                      "xfsprogs %s: structs %d; ondisk.h sizes checked %d, offsets checked %d, not checkable %d, DISAGREEMENTS %d; legacy mode %s/%s"
                   % (lt, len(narrowed), len(lin_rows_for), textcount, pt, len(seen_p), nsize, noff, nskip, bad, legacy, plegacy))
        for ab in absent:
            chk.append("not present at tag %s: %s %s (required from %s)" % (lt, ab[0], ab[1], ab[2]))
        chk += report
        if a.self_check:
            with open(a.self_check, "w", encoding="utf-8") as fh:
                fh.write("\n".join(chk) + "\n")
        sys.stderr.write(chk[0] + "\n")
        seen_k = set()
        out = []
        for r in rows:
            if r[3] not in seen_k:
                seen_k.add(r[3])
                out.append(r)
        for ab in absent:
            out.append([ab[1], "absent", "not present at %s" % lt, "%s|absent|%s" % (ab[1], lt),
                        "%s:%s@%s" % (ab[0], ab[1], lt), "absent", "required from %s" % ab[2]])
        # Not on-disk: the user API of xfs_fs.h (ioctl structures) and the in-memory forms in xfs_format.h.
        out = [r for r in out if not not_on_disk(r)]
        with open(a.out, "w", encoding="utf-8", newline="\n") as fh:
            fh.write("item\tgroup\tvalue\tkey\tref\thow\tnotes\n")
            for r in out:
                fh.write("\t".join(x.replace("\t", " ") for x in r) + "\n")
        if bad:
            raise Fail("%d disagreements with xfs_ondisk.h (see self-check)" % bad)
    except Fail as e:
        die(str(e))


if __name__ == "__main__":
    main()
