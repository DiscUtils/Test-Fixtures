#!/usr/bin/env python3
"""Triage of uncovered source files by script (SI-081 decision): flag the files that name a structure or field of the anchor lists,
so a reading worker (Sonnet) reads only flagged files and the rest go to a cheap skim or stay set aside with the script's reason.

Usage, from the repository root:
    python tools/corpus/common/triage-uncovered.py --fs <fs> --uncovered <coverage stdout | presort.tsv | report.tsv> \
        [--out triage.tsv] [--verbose] [--min-score 1] [--repo-root .] [--src-root "${CORPUS_SRC:-$HOME/.cache/corpus-src}"]

Input: the output of coverage.py (`UNCOVERED <tree>:<path>` lines), its --presort file or its --report-out file (rows whose status is
`uncovered`). Each file is read at the tag of its source in catalog/<fs>/sources.json, through one `git cat-file --batch` per
checkout (document sources from <src-root>/<name>/<version>/).

Signals per file (each counts once per distinct name):
  anchor     an `item` of an on-disk list in .corpus-work/<fs>/lists/on-disk/*.tsv (recipe lists are left out: SI-084) (C identifier,
             whole word), or a part of a dotted item (struct.field: both),
             when the name is distinctive (function distinctive: an underscore or digit, or an all-capitals macro; not a plain word)
  prose      a prose spelling of an item from the plug-in's derived_names(item, group): a feature macro's feature name (dir_index),
             a field without its prefix (hash_seed); whole word, distinctive names only
  bio        a block-I/O call (plug-in BLOCK_IO)
  writer     a writer program run with arguments (plug-in WRITER_COMMAND): scripts and tests that build an image
  library    a call into the format library (plug-in LIBRARY_API, e.g. ext2fs_*): the file reads or writes the volume
  sample     the file is an on-disk sample (plug-in SAMPLE_FILE, or binary content): a reader must handle what it holds; a text
             file beside a sample in the same directory (its expected results) gets the signal `sample-dir`
score = distinct anchor names + distinct prose names + distinct library calls (capped at 3) + bio calls (capped at 5) + 3 per writer command line (capped at 9) + 5 for a
sample, 2 for sample-dir. A file is flagged at --min-score (default 1). Output, tab separated with a header: tree, path, lines, score, flagged (yes/no),
signals (the names found, first 8). The table goes to --out (default .corpus-work/<fs>/triage.tsv), to stdout with --verbose and no --out. Summary on stderr: files, flagged, per signal. Exit 0; 2 on bad input.
The plug-in is optional; names used (each defaults to no match): derived_names, LIBRARY_API, BLOCK_IO, WRITER_COMMAND, SAMPLE_FILE.
"""
import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gitrel as G  # noqa: E402

IDENT = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
WORD = re.compile(r"[A-Za-z0-9_]+")


def read_uncovered(path):
    lines = Path(path).read_text(encoding="utf-8").splitlines()
    out = []
    if lines and lines[0].startswith("tree\tpath"):
        head = lines[0].split("\t")
        for line in lines[1:]:
            c = line.split("\t")
            if len(c) < 2:
                continue
            if "status" in head and c[head.index("status")] != "uncovered":
                continue
            out.append((c[0], c[1]))
    else:
        for line in lines:
            m = re.match(r"^UNCOVERED\s+([^\s:]+):(.*\S)", line)
            if m:
                out.append((m.group(1), m.group(2)))
    if not out:
        raise G.Fail(f"{path}: no uncovered files found")
    return out


def anchor_names(catalog, plugin):
    ident, prose = set(), set()
    files = G.list_files(G.lists_dir(catalog, "on-disk"))
    derive = getattr(plugin, "derived_names", lambda item, group: set())
    for f in files:
        for _, row in G.read_list(f)[1]:
            item, group = row["item"], row["group"]
            if IDENT.fullmatch(item):
                ident.add(item)
            elif "." in item and all(IDENT.fullmatch(p) for p in item.split(".")):
                ident.update(item.split("."))
            prose.update(derive(item, group))
    ident = {n for n in ident if distinctive(n)}
    prose = {n for n in prose if distinctive(n)} - ident
    return ident, prose


def distinctive(name):
    """a name that is not an ordinary word: it has an underscore or a digit and is at least 5 characters long (s_mode, dir_index,
    64bit), or it is an all-capitals macro of 6 or more; plain words (mode, size, blocks, time) name nothing on their own"""
    return len(name) >= 5 and (("_" in name.strip("_")) or bool(re.search(r"\d", name)) or
                               (name.isupper() and len(name) >= 6))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--fs", required=True)
    ap.add_argument("--uncovered", required=True)
    ap.add_argument("--out")
    ap.add_argument("--verbose", action="store_true")
    ap.add_argument("--min-score", type=int, default=1)
    ap.add_argument("--repo-root", default=".")
    ap.add_argument("--src-root", default=str(G.corpus_root()))
    a = ap.parse_args()
    catalog = Path(a.repo_root) / "catalog" / a.fs
    plugin = G.load_plugin(a.fs)
    files = read_uncovered(a.uncovered)
    ident, prose = anchor_names(catalog, plugin)
    bio = re.compile(getattr(plugin, "BLOCK_IO", r"(?!x)x"))
    wcmd = re.compile(getattr(plugin, "WRITER_COMMAND", r"(?!x)x"))
    sample = re.compile(getattr(plugin, "SAMPLE_FILE", r"(?!x)x"))
    lib = re.compile(getattr(plugin, "LIBRARY_API", r"(?!x)x"))
    sample_dirs = {(t, p.rsplit("/", 1)[0]) for t, p in files if "/" in p and sample.search(p)}
    srcs = {G.cache_name(s): s for s in G.read_sources(catalog) if G.source_paths(s)}
    batches = {}

    def read(tree, path):
        s = srcs.get(tree)
        if s is None:
            raise G.Fail(f"tree {tree} is not a source in sources.json")
        ver = G.pinned(s)
        if s.get("kind", "git") != "git":
            return (Path(a.src_root) / tree / ver / path).read_bytes()
        if tree not in batches:
            base = Path(a.src_root) / tree
            repo = next((d for d in sorted(base.iterdir()) if (d / ".git").exists() and d.name == ver), None) or \
                next((d for d in sorted(base.iterdir(), reverse=True) if (d / ".git").exists()), None)
            if repo is None:
                raise G.Fail(f"no checkout under {base}")
            batches[tree] = G.Batch(repo)
        got = batches[tree].get(f"{ver}:{path}")
        if got is None:
            raise G.Fail(f"cannot read {tree}:{path} at {ver}")
        return got[0]

    per = {"anchor": 0, "prose": 0, "library": 0, "bio": 0, "writer": 0, "sample": 0, "sample-dir": 0}
    rows = []
    for tree, path in files:
        try:
            body = read(tree, path)
        except G.Fail as e:
            if tree not in batches:   # no checkout at all
                raise
            batches.pop(tree)   # a partial clone's lazy fetch can end the process: the next file gets a new one
            print(f"warning: {e}", file=sys.stderr)
            rows.append((tree, path, "0", "0", "yes", "unreadable"))
            continue
        binary = b"\0" in body[:8000]
        text = body.decode("utf-8", "replace")
        sig, score, names = set(), 0, []
        if sample.search(path) or binary:
            sig.add("sample")
            score += 5
            names.append("sample" if sample.search(path) else "binary")
        if not binary:
            words = set(WORD.findall(text))
            an = sorted(ident & words)
            pr = sorted(prose & words)
            nb = len(bio.findall(text))
            nw = len(wcmd.findall(text))
            nl = len(set(m.strip() for m in lib.findall(text)))
            if nl:
                sig.add("library")
            if "sample" not in sig and "/" in path and (tree, path.rsplit("/", 1)[0]) in sample_dirs:
                sig.add("sample-dir")
                score += 2
                names.append("sample-dir")
            if an:
                sig.add("anchor")
            if pr:
                sig.add("prose")
            if nb:
                sig.add("bio")
            if nw:
                sig.add("writer")
            score += len(an) + len(pr) + min(nl, 3) + min(nb, 5) + 3 * min(nw, 3)
            names += an[:4] + pr[:4] + (["library"] if nl else []) + (["bio"] if nb else []) + (["writer-cmd"] if nw else [])
        for s in sig:
            per[s] += 1
        n_lines = text.count("\n") + (0 if text.endswith("\n") or not text else 1)
        rows.append((tree, path, str(n_lines), str(score), "yes" if score >= a.min_score else "no", ",".join(names[:8])))
    for b in batches.values():
        b.close()
    out = "tree\tpath\tlines\tscore\tflagged\tsignals\n" + "".join("\t".join(r) + "\n" for r in rows)
    where = ""
    if a.verbose and not a.out:
        sys.stdout.write(out)
    else:
        dest = Path(a.out or Path(a.repo_root) / ".corpus-work" / a.fs / "triage.tsv")
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(out, encoding="utf-8", newline="\n")
        where = f" -> {dest}"
    flagged = sum(1 for r in rows if r[4] == "yes")
    print(f"{len(rows)} uncovered file(s), {flagged} flagged (min score {a.min_score}); files per signal: {per}; "
          f"{len(ident)} anchor names, {len(prose)} prose names{where}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except G.Fail as e:
        print(f"error: {e}", file=sys.stderr)
        sys.exit(2)
