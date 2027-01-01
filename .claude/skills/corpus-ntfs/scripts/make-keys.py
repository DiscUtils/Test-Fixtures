#!/usr/bin/env python3
"""Write keys.tsv (key, tool, kind, pointer) for the NTFS catalog.

Run:  python make-keys.py --lists <lists dir> --out <keys.tsv> [--src <source cache>] [--web <saved pages>]
Needs: git, the sources pinned in catalog/ntfs/sources.json (windowsserverdocs, ntfs-3g, linux) under
       --src (default $CORPUS_SRC, else ~/.cache/corpus-src) and the saved pages (default <lists>/../web).
There are no lists/recipe/ files for NTFS: --lists only locates the saved pages. Command pages are read
with `git cat-file` (no network: GIT_NO_LAZY_FETCH=1). Exits non-zero when a source is missing or a
second count of a source disagrees with the first.
"""
import argparse
import os
import re
import subprocess
import sys
from pathlib import Path

DOCS_VER = "cadbfed605b566125b8a41402e7e375e37238ed1"
DOCS_DIR = "WindowsServerDocs/administration/windows-commands"


def die(msg):
    sys.exit(f"make-keys: {msg}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--lists", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--src", default=os.environ.get("CORPUS_SRC") or str(Path.home() / ".cache" / "corpus-src"))
    ap.add_argument("--web")
    a = ap.parse_args()
    src = Path(a.src)
    web = Path(a.web) if a.web else Path(a.lists).resolve().parent / "web"
    docs = src / "windowsserverdocs" / DOCS_VER
    env = dict(os.environ, GIT_NO_LAZY_FETCH="1")

    def git(*args):
        p = subprocess.run(["git", "-C", str(docs), *args], capture_output=True, env=env)
        if p.returncode:
            die(f"git {' '.join(args)}: {p.stderr.decode(errors='replace').strip()}")
        return p.stdout.decode("utf-8", errors="replace")

    def page(name):
        return git("cat-file", "-p", f"HEAD:{DOCS_DIR}/{name}").splitlines()

    def lines(path):
        if not path.is_file():
            die(f"missing {path}")
        return path.read_text(encoding="utf-8", errors="replace").splitlines()

    rows = {}

    def add(tool, name, kind, pointer):
        rows.setdefault(f"{tool}:{name}", (tool, kind, pointer))

    def doc_ptr(name, n):
        return f"windowsserverdocs:{DOCS_DIR}/{name}:{n}"

    # format, compact, chkdsk: the parameter table of the command page
    for tool in ("format", "compact", "chkdsk"):
        name = f"{tool}.md"
        text = page(name)
        start = next((i for i, l in enumerate(text) if re.match(r"\|\s*Parameter\s*\|", l)), None)
        if start is None:
            die(f"{name}: no parameter table")
        found, table_rows = [], 0
        for i in range(start + 2, len(text)):
            if not text[i].startswith("|"):
                break
            table_rows += 1
            m = re.match(r"\|\s*`?(/[A-Za-z?][A-Za-z0-9?]*)", text[i])
            if m:
                found.append((m.group(1), i + 1))
        positional = sum(1 for l in text[start + 2:start + 2 + table_rows] if re.match(r"\|\s*`?[<\[]", l))
        if len(found) + positional != table_rows:
            die(f"{name}: {table_rows} table rows, {len(found)} switches + {positional} operands")
        for opt, n in found:
            if opt != "/?":
                add(tool, opt, "option", doc_ptr(name, n))

    # fsutil: one key per command (rules.md section 4: fsutil:<command>)
    pages = [Path(p).name for p in git("ls-tree", "--name-only", "HEAD", DOCS_DIR + "/").split()
             if Path(p).name.startswith("fsutil-")]
    if not pages:
        die("no fsutil pages")
    for name in pages:
        cmd = name[len("fsutil-"):-len(".md")]
        hit = next((i + 1 for i, l in enumerate(page(name)) if re.match(rf"\s*fsutil {re.escape(cmd)}\b", l, re.I)), None)
        if hit is None:
            die(f"{name}: no 'fsutil {cmd}' syntax line")
        add("fsutil", cmd, "option", doc_ptr(name, hit))

    # convert (FAT to NTFS): the pinned command pages lack it; the NT 4.0 Resource Kit page has its syntax
    rk = lines(web / "nt4rk-ch22.txt")
    syn = next((i for i, l in enumerate(rk) if re.search(r"convert\s+drive:\s+/FS:NTFS", l)), None)
    if syn is None:
        die("nt4rk-ch22.txt: no convert syntax line")
    for opt in re.findall(r"(?<![A-Za-z])(/[A-Za-z]+)", re.split(r"convert\s+drive:", rk[syn])[-1]):
        add("convert", opt, "option", f"web:nt4rk-ch22.txt:{syn + 1}")

    # mkntfs: getopt tables
    mk = lines(src / "ntfs-3g" / "2026.12.17" / "ntfsprogs" / "mkntfs.c")
    sopt_at = next((i for i, l in enumerate(mk) if "*sopt =" in l), None)
    if sopt_at is None:
        die("mkntfs.c: no sopt")
    shorts = re.findall(r"[A-Za-z]", re.search(r'"(.*)"', mk[sopt_at]).group(1))
    longs = {}
    for i in range(sopt_at, sopt_at + 40):
        m = re.search(r'\{\s*"([a-z-]+)",\s*\w+_argument,\s*NULL,\s*\'(.)\'', mk[i])
        if m:
            longs[m.group(1)] = (m.group(2), i + 1)
    unnamed = {c for c, _ in longs.values()} - set(shorts)
    if len(longs) < 15 or unnamed - {"Z"}:
        die(f"mkntfs.c: long options {len(longs)}, not in sopt: {sorted(unnamed)}")
    for c in shorts:
        add("mkntfs", f"-{c}", "option", f"ntfs-3g:ntfsprogs/mkntfs.c:{sopt_at + 1}")
    for name, (c, n) in longs.items():
        add("mkntfs", f"--{name}", "option", f"ntfs-3g:ntfsprogs/mkntfs.c:{n}")

    # mount options of the three common-writer drivers
    for tool, rel, rx in (("mount", "linux/v7.3/fs/ntfs3/super.c", r'^\s*fsparam_\w+\("(\w+)"'),
                          ("mount", "linux/v7.3/fs/ntfs/super.c", r'^\s*fsparam_\w+\("(\w+)"'),
                          ("mount", "ntfs-3g/2026.12.17/src/ntfs-3g_common.c", r'^\s*\{ "(\w+)", OPT_')):
        text = lines(src / rel)
        hits = [(m.group(1), i + 1) for i, l in enumerate(text) if (m := re.match(rx, l))]
        second = sum(1 for l in text if re.match(r'^\s*(fsparam_\w+\(|\{ "[^-])', l) and ("fsparam" in l or "OPT_" in l))
        if not hits or len(hits) != second:
            die(f"{rel}: {len(hits)} options, second count {second}")
        ptr = rel.replace("linux/v7.3/", "linux:").replace("ntfs-3g/2026.12.17/", "ntfs-3g:")
        for name, n in hits:
            add(tool, name, "option", f"{ptr}:{n}")

    # registry settings of rules.md section 4
    behavior = page("fsutil-behavior.md")

    def find(text, needle, what):
        n = next((i + 1 for i, l in enumerate(text) if needle.lower() in l.lower()), None)
        if n is None:
            die(f"{what}: {needle} not found")
        return n

    for name, where, needle in (
            ("NtfsDisable8dot3NameCreation", "w2k-disktune.txt", None),
            ("NtfsDisableLastAccessUpdate", "w2k-lastaccess.txt", None),
            ("NtfsDisableLfsUpgrade", "lfs-wiki.txt", None),
            ("NtfsDisableCompression", "fsutil-behavior.md", "disablecompression {1|0}"),
            ("NtfsMftZoneReservation", "w2k-disktune.txt", None),
            ("NtfsAllowExtendedCharacterIn8dot3Name", "fsutil-behavior.md", "NtfsAllowExtendedCharacterIn8dot3Name")):
        if needle:
            add("registry", name, "config", doc_ptr(where, find(behavior, needle, where)))
        else:
            add("registry", name, "config", f"web:{where}:{find(lines(web / where), name, where)}")

    out = Path(a.out)
    with out.open("w", encoding="utf-8", newline="\n") as f:
        f.write("key\ttool\tkind\tpointer\n")
        for key in sorted(rows):
            f.write("\t".join((key, *rows[key])) + "\n")
    if len(out.read_text(encoding="utf-8").splitlines()) - 1 != len(rows):
        die("row count of the written file differs")
    kinds, tools = {}, {}
    for tool, kind, _ in rows.values():
        kinds[kind] = kinds.get(kind, 0) + 1
        tools[tool] = tools.get(tool, 0) + 1
    print(f"keys: {len(rows)} rows; kind {kinds}; tool {tools}")


if __name__ == "__main__":
    main()
