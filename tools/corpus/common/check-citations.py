#!/usr/bin/env python3
"""Check that every pointer of a catalog file exists in the pinned sources (existence only, no quote or claim checking).

Usage:
    python tools/corpus/common/check-citations.py FILE_OR_DIR... [--sources catalog/<fs>/sources.json] [--src-root DIR] [--verbose] [--report FILE]
    default output: one summary line on stderr; the problems go to --report (default .corpus-work/citation-problems.txt) or to stdout with --verbose
    e.g. catalog/<fs> .corpus-work/<fs>/lists --sources catalog/<fs>/sources.json

Needs Python 3.8 or later and git. FILE is a .jsonl catalog file (the `pointers` list of each record: cases, invariants,
writer-recipes, ledger), a .tsv list (the `ref` column of an anchor or invariant list) or sources.json (the `pointer` of each entry
of its top-level `writers`); a folder stands for its .jsonl, .tsv and sources.json files, recursively. --sources defaults to
sources.json in the first file's folder or a parent (the lists in .corpus-work/<fs>/lists/ need --sources).
Source trees are read from ${CORPUS_SRC:-$HOME/.cache/corpus-src}/<name>/<tag>/ (as fetched by tools/corpus/common/fetch-sources.sh --fs <fs>);
a tag with no folder of its own is read from any checkout of the same source with `git cat-file`. Each checkout is read through one
long-running `git cat-file --batch` process, never one git process per pointer. Run from the repository root.

A pointer is its first word, then free text (the symbol). Recognised:
  [<source>:]<path>:<line>[-<line>][@<tag>]   the file exists at the tag and the line (range) is within it. <source> is a name from
                                               sources.json (needed when the path exists in several); the tag is the source's pinned
                                               `tag` (or `version`) unless @<tag> names another, e.g. a past form at an older tag.
                                               Documents: <source>:<file>:<line> works the same.
  <source> <section>                           a spec section (`MS-VHDX 2.2.2`): a numbered heading of that source's text files
  catalog/...:<line>                           a file of the repository (a committed observation)
  <hex commit>, `commit <hex>`, <a|b|c> keys   a commit or an anchor key (`item|group|value`): accepted, not checked
Exits 1 when any pointer fails to resolve, 2 on unreadable input or a missing source checkout; it never counts a file it could not
read as a pass.
"""
import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path

LOC = re.compile(r"^(?:([^\s:/]+):)?([^\s:]+):(\d+)(?:-(\d+))?(?:@(\S+))?$")
COMMIT = re.compile(r"^[0-9a-f]{7,40}$")
SECTION = re.compile(r"^\d+(?:\.\d+)*\.?$")
HEADING = re.compile(r"^\s*(\d+(?:\.\d+)*)\.?\s+[A-Za-z(\[]")


def count_lines(data):
    return data.count(b"\n") + (0 if not data or data.endswith(b"\n") else 1)


def cache_name(source):
    if source.get("repo"):
        return re.sub(r"\.git$", "", source["repo"].rstrip("/").rsplit("/", 1)[-1])
    return source["name"].lower()


def pinned(source):
    revs = source.get("revisions") or []
    last = revs[-1].get("version") if revs and isinstance(revs[-1], dict) else None
    return source.get("tag") or source.get("version") or last


class Batch:
    """One `git cat-file --batch` process per checkout, kept open for the whole run."""

    def __init__(self, repo):
        self.proc = subprocess.Popen(["git", "-C", str(repo), "cat-file", "--batch"], stdin=subprocess.PIPE, stdout=subprocess.PIPE)

    def get(self, spec):
        """(type, bytes) of the object named by spec, or None when it does not exist."""
        self.proc.stdin.write(spec.encode("utf-8") + b"\n")
        self.proc.stdin.flush()
        header = self.proc.stdout.readline()
        if not header:
            raise RuntimeError(f"git cat-file --batch stopped while reading {spec}")
        parts = header.split()
        if len(parts) != 3 or parts[1] in (b"missing", b"ambiguous"):
            return None
        data = self.proc.stdout.read(int(parts[2]))
        self.proc.stdout.read(1)
        return parts[1], data

    def close(self):
        self.proc.stdin.close()
        self.proc.wait()


class Trees:
    def __init__(self, sources, root, repo_root):
        self.root, self.repo_root = Path(root), Path(repo_root)
        self.sources = [s for s in sources if isinstance(s, dict) and s.get("name") and s.get("kind") != "observed"]
        self.missing = sorted({cache_name(s) for s in self.sources if not (self.root / cache_name(s)).is_dir()})
        self.batches, self.cache = {}, {}

    def close(self):
        for batch in self.batches.values():
            batch.close()

    def checkouts(self, name):
        base = self.root / name
        return [d for d in sorted(base.iterdir()) if (d / ".git").exists()] if base.is_dir() else []

    def batch(self, repo):
        if repo not in self.batches:
            self.batches[repo] = Batch(repo)
        return self.batches[repo]

    def lines(self, source, tag, path):
        """Number of lines of `path` at `tag` of the source: None when absent."""
        name = cache_name(source)
        key = (name, tag, path)
        if key not in self.cache:
            result = None
            direct = self.root / name / tag / path
            if direct.is_file():
                result = count_lines(direct.read_bytes())
            else:
                for repo in self.checkouts(name):
                    got = self.batch(repo).get(f"{tag}:{path}")
                    if got and got[0] == b"blob":
                        result = count_lines(got[1])
                        break
            self.cache[key] = result
        return self.cache[key]

    def has_tag(self, source, tag):
        name = cache_name(source)
        key = (name, tag, None)
        if key not in self.cache:
            self.cache[key] = (self.root / name / tag).is_dir() or any(
                self.batch(repo).get(f"{tag}^{{commit}}") is not None for repo in self.checkouts(name))
        return self.cache[key]

    def sections(self, source):
        """Numbers of the numbered headings in a document source's text files."""
        key = (source["name"], "sections")
        if key not in self.cache:
            base = self.root / cache_name(source) / str(pinned(source))
            paths = source.get("paths") or (source["revisions"][-1].get("paths") if source.get("revisions") else None)
            files = [base / p for p in paths] if paths else sorted(base.rglob("*.txt"))
            found = set()
            for f in files:
                if f.is_file():
                    for line in f.read_text(encoding="utf-8", errors="replace").splitlines():
                        m = HEADING.match(line)
                        if m:
                            found.add(m.group(1))
            self.cache[key] = found if base.is_dir() else None
        return self.cache[key]

    def by_name(self, name):
        return [s for s in self.sources if name.lower() in (s["name"].lower(), cache_name(s).lower())]


def check(trees, pointer, counts):
    """List of problems (strings) for one pointer."""
    text = pointer.strip()
    if not text:
        return ["empty pointer"]
    if text.startswith("commit "):
        text = text[7:].strip()
    word = text.split(None, 1)[0]
    if COMMIT.match(word):
        counts["commit"] += 1
        return []
    if "|" in word:
        counts["anchor key"] += 1
        return []
    for source in sorted(trees.sources, key=lambda s: -len(s["name"])):
        name = source["name"]
        if text.lower().startswith(name.lower() + " "):
            rest = text[len(name):].split(None, 1)[0]
            if SECTION.match(rest):
                counts["section"] += 1
                found = trees.sections(source)
                if found is None:
                    return [f"no text of {name} {pinned(source)} under {trees.root}"]
                if rest.rstrip(".") not in found:
                    return [f"section {rest} is not a numbered heading of {name} {pinned(source)}"]
                return []
    m = LOC.match(word)
    if not m:
        hint = " (a file pointer needs :line)" if re.search(r"[./]", word) and ":" not in word else ""
        return [f"not a recognised pointer{hint}: {word[:60]}"]
    prefix, path, first, last, at = m.group(1), m.group(2), int(m.group(3)), m.group(4), m.group(5)
    last = int(last) if last else first
    counts["file"] += 1
    if first < 1:
        return ["line numbers start at 1"]
    if last < first:
        return [f"line range {first}-{last} runs backwards"]
    if path.startswith("catalog/"):
        local = trees.repo_root / path
        total = count_lines(local.read_bytes()) if local.is_file() else None
        where = "the repository"
    else:
        candidates = trees.by_name(prefix) if prefix else trees.sources
        if prefix and not candidates:
            return [f"unknown source {prefix!r} (sources: {', '.join(s['name'] for s in trees.sources)})"]
        hits, seen, tags = [], set(), []
        for s in candidates:
            tag = at or pinned(s)
            if not tag or (cache_name(s), tag) in seen:
                continue
            seen.add((cache_name(s), tag))
            n = trees.lines(s, str(tag), path)
            tags.append((s, str(tag)))
            if n is not None:
                hits.append((s["name"], tag, n))
        if len(hits) > 1:
            return [f"{path} exists in several sources ({', '.join(h[0] for h in hits)}): prefix the pointer with a source name"]
        if not hits:
            if at and not any(trees.has_tag(s, at) for s, _ in tags):
                return [f"tag {at} not found in any checkout of {', '.join(sorted({cache_name(s) for s, _ in tags}))}"]
            return [f"{path} not found at {', '.join(sorted({t for _, t in tags})) or 'any tag'} in "
                    f"{prefix or 'any source'}"]
        where, total = f"{hits[0][0]} {hits[0][1]}", hits[0][2]
    if total is None:
        return [f"{path} not found in {where}"]
    if last > total:
        return [f"line {last} is beyond the end of {path} ({total} lines) at {where}"]
    return []


def collect(paths):
    files = []
    for p in paths:
        p = Path(p)
        if p.is_dir():
            files += sorted(list(p.rglob("*.jsonl")) + list(p.rglob("*.tsv")) + list(p.rglob("sources.json")))
        elif p.is_file():
            files.append(p)
        else:
            die(f"{p}: not found")
    return files


def pointers_of(path, problems):
    """Yield (line, id, where, pointer) for every pointer of a file; bad lines are reported, not fatal."""
    text = path.read_text(encoding="utf-8-sig")
    if path.suffix == ".json":
        try:
            data = json.loads(text)
        except json.JSONDecodeError as error:
            problems.append(f"{path.name}:1: not JSON ({error})")
            return
        writers = data.get("writers") if isinstance(data, dict) else None
        for i, wr in enumerate(writers if isinstance(writers, list) else []):
            if isinstance(wr, dict) and wr.get("pointer"):
                yield 1, wr.get("writer", "?"), f"writers[{i}].pointer", str(wr["pointer"])
        return
    if path.suffix == ".tsv":
        rows = [(n, l.rstrip("\r").split("\t")) for n, l in enumerate(text.split("\n"), 1) if l.strip()]
        header = rows[0][1] if rows else []
        col = next((header.index(c) for c in ("ref", "pointer") if c in header), None)
        if col is None:
            problems.append(f"{path.name}:1: no ref or pointer column in the header")
            return
        for n, cells in rows[1:]:
            yield n, cells[0] if cells else "?", f"{header[col]}", cells[col] if len(cells) > col else ""
        return
    for n, raw in enumerate(text.split("\n"), 1):
        if not raw.strip():
            continue
        try:
            rec = json.loads(raw)
        except json.JSONDecodeError as error:
            problems.append(f"{path.name}:{n}: not JSON ({error})")
            continue
        if not isinstance(rec, dict):
            problems.append(f"{path.name}:{n}: not a JSON object (got {type(rec).__name__})")
            continue
        rid = rec.get("id", "?")
        pointers = rec.get("pointers")
        if pointers is None:
            continue
        if not isinstance(pointers, list):
            problems.append(f"{path.name}:{n} {rid}: pointers must be a list")
            continue
        for i, pointer in enumerate(pointers):
            yield n, rid, f"pointers[{i}]", pointer if isinstance(pointer, str) else json.dumps(pointer)


def die(message):
    print(message, file=sys.stderr)
    sys.exit(2)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("files", nargs="+")
    ap.add_argument("--sources")
    ap.add_argument("--src-root", default=os.environ.get("CORPUS_SRC") or str(Path.home() / ".cache" / "corpus-src"))
    ap.add_argument("--repo-root", default=".")
    ap.add_argument("--verbose", action="store_true")
    ap.add_argument("--report")
    a = ap.parse_args()
    files = collect(a.files)
    if not files:
        die("no .jsonl or .tsv file to check")
    sources_file = Path(a.sources) if a.sources else next(
        (c for c in (d / "sources.json" for d in list(files[0].parents)[:3]) if c.is_file()), None)
    if not sources_file or not sources_file.is_file():
        die("sources.json not found; pass --sources")
    try:
        sources = json.loads(sources_file.read_text(encoding="utf-8-sig"))
    except json.JSONDecodeError as error:
        die(f"{sources_file}: not JSON ({error})")
    sources = sources.get("sources", sources) if isinstance(sources, dict) else sources
    if not isinstance(sources, list):
        die(f"{sources_file}: expected a list of sources")
    trees = Trees(sources, a.src_root, a.repo_root)
    if trees.missing:
        die(f"no checkout under {trees.root} for: {', '.join(trees.missing)}; run tools/corpus/common/fetch-sources.sh --fs <fs> or set CORPUS_SRC")
    problems, total = [], 0
    counts = {"file": 0, "section": 0, "commit": 0, "anchor key": 0}
    try:
        for path in files:
            for line, rid, where, pointer in pointers_of(path, problems):
                total += 1
                for msg in check(trees, pointer, counts):
                    problems.append(f"{path.name}:{line} {rid}: {where} '{pointer[:70]}': {msg}")
    finally:
        trees.close()
    where = ""
    if problems and a.verbose:
        print("\n".join(problems))
    elif problems:
        rep = Path(a.report or Path(a.repo_root) / ".corpus-work" / "citation-problems.txt")
        rep.parent.mkdir(parents=True, exist_ok=True)
        rep.write_text("\n".join(problems) + "\n", encoding="utf-8")
        where = f"; details in {rep}"
    print(f"{total} pointer(s): {counts['file']} file, {counts['section']} section, {counts['commit']} commit and "
          f"{counts['anchor key']} anchor key (the last two not checked); {len(problems)} problem(s)" + where, file=sys.stderr)
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()
