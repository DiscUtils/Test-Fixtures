#!/usr/bin/env python3
"""Check that every pointer of a catalog file exists in the pinned sources (existence only, no quote or claim checking).

Usage:
    python tools/corpus/common/check-citations.py FILE_OR_DIR... [--sources catalog/<fs>/sources.json] [--src-root DIR] [--verbose] [--report FILE] [--sites]
    default output: one summary line on stderr; the problems go to --report (default .corpus-work/citation-problems.txt) or to stdout with --verbose
    e.g. catalog/<fs> .corpus-work/<fs>/lists --sources catalog/<fs>/sources.json

Needs Python 3.8 or later and git. FILE is a .jsonl catalog file (the `pointers` list of each record: cases,
writer-recipes, ledger, candidate lines), a .tsv with a column `ref` (the extracted lists) or `pointer` (candidates, whose cell may hold
several with `; ` between them or none; keys, locators) or sources.json (the `pointer` of each entry of its top-level `writers`); a folder
stands for its .jsonl, .tsv and sources.json files, recursively, without the tables that have no such column. --sources defaults to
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
--sites (broken images: a pointer names the check site) also fails a code pointer (.c .h .cc .cpp .rs .go .py) whose single cited
line is blank, a comment or only a brace, a function definition (cite the `if` or the error call inside it), or the middle of a
statement (cite the line it starts on; a line inside a multi-line `if` or `while` condition, or one holding an error call or
the quoted message, passes), and one whose symbol text quotes a message (8+ characters in double quotes) that is not in the cited
statement; each message names the line to cite when it can find one. A range passes the first three when any line of it is code.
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
MD_HEADING = re.compile(r"^#{1,6}\s+(\d+(?:\.\d+)*)\.?\s+\S")   # in a .md file: only its # headings, never a numbered list item


def count_lines(data):
    return data.count(b"\n") + (0 if not data or data.endswith(b"\n") else 1)


def cache_name(source):
    if source.get("repo"):
        return source["name"]   # as fetch-sources.sh names it, whatever the repository is called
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

    def data(self, source, tag, path):
        """Bytes of `path` at `tag` of the source: None when absent."""
        name = cache_name(source)
        key = (name, tag, path, "data")
        if key not in self.cache:
            result = None
            direct = self.root / name / tag / path
            if direct.is_file():
                result = direct.read_bytes()
            else:
                for repo in self.checkouts(name):
                    got = self.batch(repo).get(f"{tag}:{path}")
                    if got and got[0] == b"blob":
                        result = got[1]
                        break
            self.cache[key] = result
        return self.cache[key]

    def lines(self, source, tag, path):
        """Number of lines of `path` at `tag` of the source: None when absent."""
        data = self.data(source, tag, path)
        return None if data is None else count_lines(data)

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
            files = [base / p for p in paths] if paths else sorted([*base.rglob("*.txt"), *base.rglob("*.md")])
            found = set()
            for f in files:
                if f.is_file():
                    for line in f.read_text(encoding="utf-8", errors="replace").splitlines():
                        m = (MD_HEADING if f.suffix.lower() == ".md" else HEADING).match(line)
                        if m:
                            found.add(m.group(1))
            self.cache[key] = found if base.is_dir() else None
        return self.cache[key]

    def by_name(self, name):
        return [s for s in self.sources if name.lower() in (s["name"].lower(), cache_name(s).lower())]


def check(trees, pointer, counts, sites=False):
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
                hits.append((s["name"], tag, n, s))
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
    if sites and not path.startswith("catalog/") and Path(path).suffix.lower() in CODE:
        data = trees.data(hits[0][3], str(hits[0][1]), path)
        symbol = text.split(None, 1)[1] if len(text.split(None, 1)) > 1 else ""
        return site_problems(data.decode("utf-8", errors="replace").split("\n"), first, last, symbol, Path(path).suffix.lower())
    return []


CODE = {".c", ".h", ".cc", ".cpp", ".rs", ".go", ".py"}
SIGNATURE = [
    re.compile(r"^(?:pub(?:\([^)]*\))?\s+)?(?:const\s+)?(?:async\s+)?(?:unsafe\s+)?(?:extern\s+\S+\s+)?fn\s+(\w+)"),  # Rust
    re.compile(r"^func\s+(?:\([^)]*\)\s*)?(\w+)"),                                                                    # Go
    re.compile(r"^(?:async\s+)?def\s+(\w+)"),                                                                         # Python
]
C_SIGNATURE = re.compile(r"^[A-Za-z_][\w\s\*]*?\b(\w+)\s*\(")
NOT_DEF = {"if", "for", "while", "switch", "return", "sizeof", "do", "else", "case", "goto"}
CONT_END = ("(", "[", "&&", "||", "+", "|", "=", "?", "<<", ">>", "->")
CONT_START = (".", "&&", "||", "?", ")", "|", ": ", "->")
CONDITION = re.compile(r"^(?:}\s*)?(?:else\s+)?(?:if|while|elif)\b|\b(?:BUG_ON|WARN_ON(?:_ONCE)?|assert|ensure!|XFS_IS_CORRUPT|"
                       r"XFS_TEST_ERROR|unlikely|likely)\s*\(")
ERRCALL = re.compile(r"\b(?:log_\w+|do_warn|do_error|do_abort|printk|pr_(?:err|warn|info|notice)|\w+_(?:err|error|warn|warning|msg|"
                     r"alert|notice)|context|with_context|ok_or(?:_else)?|map_err|expect|bail!|anyhow!|ensure!|Err|panic!|raise|BUG|"
                     r"goto)\b|\?;?$|return\s+-?E[A-Z]+")


def quoted(symbol):
    """Quoted fragments (8+ characters) of a pointer's symbol text, pairing quotes left to right; an unclosed last one counts."""
    parts = symbol.split('"')
    return [p.strip() for p in parts[1::2] if len(p.strip()) >= 8]


def code_of(line, ext):
    """The line without its comment and surrounding space; '' for a blank or comment-only line."""
    s = line.strip()
    if ext == ".py":
        return "" if s.startswith("#") else s.split("  #", 1)[0].strip()
    if s.startswith(("//", "/*", "*/")) or s == "*" or re.match(r"\*\s|\*\*", s):
        return ""
    s = re.sub(r'"(?:\\.|[^"\\])*"', '""', s)
    s = re.sub(r"'(?:\\.|[^'\\])'", "''", s)
    s = re.sub(r"/\*.*?\*/", "", s)
    return re.sub(r"\s//.*$", "", s).strip()


def site_problems(lines, first, last, symbol, ext):
    """Problems of a pointer that should name a check site: the cited line is blank, a comment, a brace, a definition or the
    middle of a statement, or a quoted message in the symbol text is not on it."""
    def code(n):
        return code_of(lines[n - 1], ext) if 1 <= n <= len(lines) else ""

    def prev(n):
        n -= 1
        while n >= 1 and not code(n):
            n -= 1
        return n

    def definition(n):
        raw, c = lines[n - 1], code(n)
        for pat in SIGNATURE:
            m = pat.match(c)
            if m:
                return m.group(1)
        if ext in (".c", ".h", ".cc", ".cpp") and raw[:1] not in (" ", "\t", "#", "}", "{") and not c.endswith(";"):
            m = C_SIGNATURE.match(c) or re.match(r"^(\w+)\s*\(", c)
            if m and m.group(1) not in NOT_DEF and not c.startswith("typedef") and "=" not in c.split("(", 1)[0]:
                return m.group(1)
        return None

    def statement_start(n):
        """The first line of the statement line n belongs to: step back over a line that ends in an operator (or before a line
        that starts with one), and to the line whose open bracket is still open at line n."""
        start = n
        for _ in range(120):
            p = prev(start)
            if p < 1:
                break
            if code(p).endswith(CONT_END) or code(start).startswith(CONT_START):
                start = p
                continue
            bal, q, found = 0, p, None
            for _ in range(30):
                if q < 1:
                    break
                qc = code(q)
                bal += qc.count("(") + qc.count("[") - qc.count(")") - qc.count("]")
                if bal > 0:
                    found = q
                    break
                if qc.endswith((";", "{", "}")):
                    break
                q = prev(q)
            if found is None:
                break
            start = found
        return start

    problems = []
    rng = range(first, last + 1)
    real = [n for n in rng if code(n) and not re.fullmatch(r"[{}()\[\];,\s]*|}?\s*else\s*{?|#\s*(?:endif|else)\b.*", code(n))]
    if not real:
        what = "blank or a comment" if not any(code(n) for n in rng) else "only a brace or `else`"
        near = next((m for d in range(1, 8) for m in (first - d, last + d) if 1 <= m <= len(lines) and code(m)
                     and not re.fullmatch(r"[{}()\[\];,\s]*", code(m))), None)
        problems.append(f"line {first if first == last else f'{first}-{last}'} is {what}, not a check site"
                        + (f" (nearest code: line {near})" if near else ""))
    elif first == last:
        name = definition(first)
        if name:
            problems.append(f"line {first} is the definition of {name}, not a check site: cite the `if` or the error call inside it")
        else:
            start = statement_start(first)
            if start != first and definition(start):
                problems.append(f"line {first} is part of the definition of {definition(start)} (line {start}), not a check site: "
                                f"cite the `if` or the error call inside it")
            elif start != first and not CONDITION.search(code(start)) and not ERRCALL.search(code(first)) and not any(
                    q[:24] in lines[first - 1] for q in quoted(symbol)):
                problems.append(f"line {first} continues the statement that starts at line {start}: cite line {start}")
    end = last
    while end < min(len(lines), last + 8) and not code(end).endswith((";", "{", "}", ":")):
        end += 1
    span = range(statement_start(first) if first == last else first, end + 1)
    for frag in quoted(symbol):
        needle = frag[:24]
        if any(needle in lines[n - 1] for n in span if 1 <= n <= len(lines)):
            continue
        near = [m for m in range(max(1, first - 40), min(len(lines), last + 40) + 1) if needle in lines[m - 1]]
        problems.append(f"quoted text \"{needle}\" is not on the cited line"
                        + (f"; it is on line {min(near, key=lambda m: abs(m - first))}" if near else " nor within 40 lines"))
    return problems


def has_pointers(path):
    """whether the first line of the table names a column `ref` or `pointer`"""
    with path.open(encoding="utf-8-sig") as f:
        return bool({"ref", "pointer"} & set(f.readline().rstrip("\r\n").split("\t")))


def collect(paths):
    files = []
    for p in paths:
        p = Path(p)
        if p.is_dir():
            files += sorted(list(p.rglob("*.jsonl")) + [t for t in p.rglob("*.tsv") if has_pointers(t)] + list(p.rglob("sources.json")))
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
        several = path.name == "candidates.tsv"
        for n, cells in rows[1:]:
            cell = cells[col] if len(cells) > col else ""
            for pointer in [x for x in cell.split("; ") if x.strip()] if several else [cell]:
                yield n, cells[0], header[col], pointer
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
    ap.add_argument("--sites", action="store_true", help="also check that each code pointer names a check site (see the header)")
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
                for msg in check(trees, pointer, counts, a.sites):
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
