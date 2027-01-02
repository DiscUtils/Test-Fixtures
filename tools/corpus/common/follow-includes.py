#!/usr/bin/env python3
"""Headers the sources include but sources.json does not fetch (SI-041): run after the paths are fetched, before research.

Usage, from the repository root:
    python tools/corpus/common/follow-includes.py --fs <fs> [--repo-root .] [--src-root "${CORPUS_SRC:-$HOME/.cache/corpus-src}"]
        [--out FILE] [--verbose]

For every git source of catalog/<fs>/sources.json, every C file (.c, .h) under its `paths` at its tag is read (one `git cat-file
--batch` per checkout) and its `#include` lines are followed one level: `#include "x.h"` is looked up beside the including file, then
under the include roots; `#include <x/y.h>` under the include roots only. Include roots per tree come from the plug-in
(.claude/skills/corpus-<fs>/scripts/plugin.py, INCLUDE_ROOTS {tree: [dir/, ...]}; default: the tree's top level and include/). A header that exists in
the tree and is not under the source's `paths` is listed; one that exists nowhere in the tree (libc, generated, another project) is
counted, not listed.
Output (to --out, default .corpus-work/<fs>/includes.tsv; to stdout with --verbose; stderr gets one summary line), tab separated with a header: tree, header, included_by (count), first includer; most-included first. The orchestrator
adds the headers that define on-disk structures or constants the sources use, and leaves kernel or library plumbing out. Exit 1 when any header is listed (add it to
`paths`, or record why not), 0 when none, 2 on bad input. Python 3.9+, git.
"""
import argparse
import re
import sys
from pathlib import Path, PurePosixPath

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gitrel as G  # noqa: E402

INCLUDE = re.compile(r'^\s*#\s*include\s*([<"])([^>"]+)[>"]', re.M)


def norm(p):
    parts = []
    for x in PurePosixPath(p).parts:
        if x == "..":
            if parts:
                parts.pop()
        elif x != ".":
            parts.append(x)
    return "/".join(parts)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--fs", required=True)
    ap.add_argument("--repo-root", default=".")
    ap.add_argument("--src-root", default=str(G.corpus_root()))
    ap.add_argument("--out")
    ap.add_argument("--verbose", action="store_true")
    a = ap.parse_args()
    catalog = Path(a.repo_root) / "catalog" / a.fs
    plugin = G.load_plugin(a.fs)
    roots_of = getattr(plugin, "INCLUDE_ROOTS", {})
    found, outside = [], 0
    for s in G.read_sources(catalog):
        if s.get("kind", "git") != "git" or not s.get("paths") or not s.get("tag"):
            continue
        name, tag, paths = G.cache_name(s), s["tag"], s["paths"]
        base = Path(a.src_root) / name
        repos = [d for d in sorted(base.iterdir()) if (d / ".git").exists()] if base.is_dir() else []
        repo = next((d for d in repos if d.name == tag), repos[-1] if repos else None)
        if repo is None:
            raise G.Fail(f"no checkout under {base}")
        p = G.run(repo, "ls-tree", "-r", "-z", "--name-only", tag)
        if p.returncode:
            raise G.Fail(f"{name}: git ls-tree {tag} failed")
        allfiles = set(x for x in p.stdout.decode("utf-8", "replace").split("\0") if x)

        def covered(f):
            return any(f == q or (q.endswith("/") and f.startswith(q)) for q in paths)
        mine = sorted(f for f in allfiles if covered(f) and f.endswith((".c", ".h")))
        roots = roots_of.get(s["name"], roots_of.get(name, ["", "include/"]))
        batch = G.Batch(repo)
        missing = {}
        for f in mine:
            got = batch.get(f"{tag}:{f}")
            if not got:
                raise G.Fail(f"{name}: cannot read {f} at {tag}")
            for m in INCLUDE.finditer(got[0].decode("utf-8", "replace")):
                inc = m.group(2).strip()
                cands = ([norm(str(PurePosixPath(f).parent / inc))] if m.group(1) == '"' else []) + [norm(r + inc) for r in roots]
                hit = next((c for c in cands if c in allfiles), None)
                if hit is None:
                    outside += 1
                    continue
                if not covered(hit):
                    missing.setdefault(hit, []).append(f)
        batch.close()
        for h, by in sorted(missing.items()):
            found.append((name, h, len(by), by[0]))
    found.sort(key=lambda r: (r[0], -r[2], r[1]))
    table = "tree\theader\tincluded_by\tfirst_includer\n" + "".join("\t".join(map(str, r)) + "\n" for r in found)
    where = ""
    if a.verbose and not a.out:
        print(table, end="")
    else:
        dest = Path(a.out or Path(a.repo_root) / ".corpus-work" / a.fs / "includes.tsv")
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(table, encoding="utf-8", newline="\n")
        where = f"; list in {dest}"
    print(f"{len(found)} header(s) included from the sources and not under their paths; {outside} include(s) resolve to no file "
          f"of the tree (libc, generated or another project){where}", file=sys.stderr)
    return 1 if found else 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except G.Fail as e:
        print(f"error: {e}", file=sys.stderr)
        sys.exit(2)
