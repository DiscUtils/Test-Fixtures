#!/usr/bin/env python3
"""List recipe/kernel-config: squashfs reader parameters (Kconfig, mount options, module params).

Run: python kernel_config.py --out kernel-config.tsv [--src-root DIR] [--linux-tag v7.3] [--at-tag TAG | linux=TAG]
Reads fs/squashfs/Kconfig, fs/squashfs/super.c and greps fs/squashfs for module_param.
Exit non-zero on missing input or self-check mismatch.
"""
import argparse, os, re, sys

REQUIRED_FROM = {"linux": "v4.0"}  # Kconfig/super.c exist in all surveyed tags

HOW = {
    "SQUASHFS": "master switch: builds the squashfs reader (tristate, needs BLOCK)",
    "SQUASHFS_FILE_CACHE": "choice: decompress file data into an intermediate buffer, then memcpy to page cache (file_cache.c)",
    "SQUASHFS_FILE_DIRECT": "choice: decompress file data directly into page cache (file_direct.c, page_actor)",
    "SQUASHFS_DECOMP_SINGLE": "hidden: single decompressor (decompressor_single.c)",
    "SQUASHFS_DECOMP_MULTI": "hidden: multiple decompressors, up to 2 per core (decompressor_multi.c)",
    "SQUASHFS_DECOMP_MULTI_PERCPU": "hidden: one decompressor per CPU (decompressor_multi_percpu.c)",
    "SQUASHFS_CHOICE_DECOMP_BY_MOUNT": "builds all parallel modes; mode chosen by threads= mount option, default single",
    "SQUASHFS_COMPILE_DECOMP_SINGLE": "choice: compile-time single-threaded decompression",
    "SQUASHFS_COMPILE_DECOMP_MULTI": "choice: compile-time multi decompressor",
    "SQUASHFS_COMPILE_DECOMP_MULTI_PERCPU": "choice: compile-time percpu decompressor",
    "SQUASHFS_MOUNT_DECOMP_THREADS": "adds the threads= mount parameter",
    "SQUASHFS_XATTR": "enables reading extended attributes (xattr.c, xattr_id.c)",
    "SQUASHFS_COMP_CACHE_FULL": "caches all compressed blocks in the page cache (more memory, fewer re-reads)",
    "SQUASHFS_ZLIB": "reader supports zlib (id 1) compressed filesystems",
    "SQUASHFS_LZ4": "reader supports lz4 (id 5) compressed filesystems",
    "SQUASHFS_LZO": "reader supports lzo (id 3) compressed filesystems",
    "SQUASHFS_XZ": "reader supports xz (id 4) compressed filesystems",
    "SQUASHFS_ZSTD": "reader supports zstd (id 6) compressed filesystems",
    "SQUASHFS_4K_DEVBLK_SIZE": "forces 4K device block size (sb_min_blocksize) instead of 1K/device minimum",
    "SQUASHFS_EMBEDDED": "exposes SQUASHFS_FRAGMENT_CACHE_SIZE for editing",
    "SQUASHFS_FRAGMENT_CACHE_SIZE": "number of fragment blocks cached (default 3, min 1)",
}


def tagdir(root, tag):
    return os.path.join(root, "linux", tag, "fs", "squashfs")


def parse_kconfig(path):
    lines = open(path, encoding="utf-8").read().split("\n")
    out, cur, choice = [], None, None
    for i, l in enumerate(lines, 1):
        m = re.match(r"^(config|menuconfig)\s+(\w+)", l)
        if m:
            cur = {"name": m.group(2), "line": i, "type": "", "prompt": "", "default": "", "dep": [], "sel": [], "choice": choice}
            out.append(cur)
            continue
        if l.startswith("choice"):
            choice = {"line": i, "prompt": ""}
            cur = None
            continue
        if l.startswith("endchoice"):
            choice = None
            cur = None
            continue
        if cur is None:
            continue
        s = l.strip()
        if s == "help":
            cur = None
            continue
        m = re.match(r"(tristate|bool|int|def_bool)\b\s*(?:\"([^\"]*)\")?(.*)", s)
        if m and not cur["type"]:
            cur["type"] = m.group(1)
            cur["prompt"] = m.group(2) or ""
            if m.group(1) == "def_bool":
                cur["default"] = m.group(3).strip()
            if " if " in m.group(3):
                cur["dep"].append("prompt if" + m.group(3).split(" if ", 1)[1])
            continue
        m = re.match(r"default\s+\"?([^\"\s]+)\"?", s)
        if m:
            cur["default"] = m.group(1)
        m = re.match(r"depends on (.*)", s)
        if m:
            cur["dep"].append(m.group(1))
        m = re.match(r"select (\w+)", s)
        if m:
            cur["sel"].append(m.group(1))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--src-root", default=os.environ.get("CORPUS_SRC") or os.path.expanduser("~/.cache/corpus-src"))
    ap.add_argument("--linux-tag", default="v7.3")
    ap.add_argument("--at-tag", default=None)
    a = ap.parse_args()
    tag, suffix = a.linux_tag, ""
    if a.at_tag:
        t = a.at_tag.split(",")[0]
        tag = t.split("=", 1)[1] if "=" in t else t
        suffix = "@" + tag
    d = tagdir(a.src_root, tag)
    kc, sp = os.path.join(d, "Kconfig"), os.path.join(d, "super.c")
    for p in (kc, sp):
        if not os.path.isfile(p):
            if suffix:
                open(a.out, "w", encoding="utf-8").write("item\tgroup\tvalue\tkey\tref\thow\tnotes\n"
                    f"not present\tmissing\t\tnot present|missing|\tlinux:{p}{suffix}\tnot present at {tag}\t\n")
                return 0
            sys.exit(f"missing input {p}")
    rows = []

    def add(item, group, value, ref, line, sym, how, notes=""):
        rows.append((item, group, value, f"{item}|{group}|{value}", f"linux:fs/squashfs/{ref}:{line} {sym}{suffix}", how, notes))

    entries = parse_kconfig(kc)
    for e in entries:
        n = e["name"]
        vals = e["type"]
        if e["default"]:
            vals += f" default {e['default']}"
        vals = vals.strip() or "?"
        notes = []
        if e["choice"]:
            notes.append("member of a choice")
        if e["dep"]:
            notes.append("depends " + "; ".join(e["dep"]))
        if e["sel"]:
            notes.append("selects " + ",".join(e["sel"]))
        if e["prompt"]:
            notes.append("prompt: " + e["prompt"])
        add("CONFIG_" + n, "kconfig", vals, "Kconfig", e["line"], n, HOW.get(n, e["prompt"] or "see Kconfig"), "; ".join(notes))

    src = open(sp, encoding="utf-8").read().split("\n")
    tables, specs = {}, []
    cur = None
    for i, l in enumerate(src, 1):
        m = re.match(r"static const struct constant_table (\w+)\[\]", l)
        if m:
            cur = (m.group(1), [])
            tables[m.group(1)] = (i, cur[1])
            continue
        if cur:
            m = re.match(r'\s*\{\s*"(\w+)"', l)
            if m:
                cur[1].append(m.group(1))
            if l.startswith("};"):
                cur = None
        m = re.match(r'\s*fsparam_(\w+)\("(\w+)",\s*(\w+)(?:,\s*(\w+))?\)', l)
        if m:
            specs.append((i, m.group(1), m.group(2), m.group(3), m.group(4)))
    mhow = {
        "errors": "on read errors: continue = log and return error; panic = panic the kernel (msblk->panic_on_errors)",
        "threads": "selects decompressor parallel mode/thread count (needs CONFIG_SQUASHFS_MOUNT_DECOMP_THREADS)",
    }
    for i, kind, name, opt, tbl in specs:
        if tbl and tbl in tables:
            val = "enum " + "|".join(tables[tbl][1])
        elif name == "threads":
            val = "string: single|multi|percpu|<n> (n>=1; see squashfs_parse_param_threads)"
        else:
            val = kind
        add(name, "mount", val, "super.c", i, f"fsparam_{kind} {opt}", mhow.get(name, f"mount option {name}"),
            "compiled in only if CONFIG_SQUASHFS_MOUNT_DECOMP_THREADS" if name == "threads" else "")
    # module params
    mp = 0
    for fn in sorted(os.listdir(d)):
        if fn.endswith((".c", ".h")):
            for i, l in enumerate(open(os.path.join(d, fn), encoding="utf-8"), 1):
                if re.search(r"\bmodule_param\w*\(|MODULE_PARM", l):
                    mp += 1
                    add(l.strip(), "module", "see source", fn, i, "module_param", "module parameter")
    if mp == 0:
        add("(none)", "module", "none", "super.c", 1, "module_init", "squashfs defines no module parameters",
            "grep of fs/squashfs for module_param/MODULE_PARM found nothing")

    # self-check: count a second way
    raw = open(kc, encoding="utf-8").read()
    n_cfg = len(re.findall(r"(?m)^config ", raw))
    n_kc = sum(1 for r in rows if r[1] == "kconfig")
    n_fs = len(re.findall(r"fsparam_\w+\(\"", "\n".join(src)))
    n_mt = sum(1 for r in rows if r[1] == "mount")
    if n_cfg != n_kc or n_fs != n_mt or len({r[3] for r in rows}) != len(rows):
        sys.exit(f"self-check FAILED: kconfig {n_kc}/{n_cfg} mount {n_mt}/{n_fs} unique={len({r[3] for r in rows})}/{len(rows)}")
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    with open(a.out, "w", encoding="utf-8", newline="\n") as f:
        f.write("item\tgroup\tvalue\tkey\tref\thow\tnotes\n")
        for r in rows:
            f.write("\t".join(x.replace("\t", " ") for x in r) + "\n")
    print(f"ok: {n_kc} kconfig, {n_mt} mount, {mp} module; self-check passed")


if __name__ == "__main__":
    main()
