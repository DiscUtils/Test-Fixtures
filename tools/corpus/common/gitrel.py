"""Shared helpers for the corpus tools: plug-in loading, source trees and their text, release tags, first release of a commit,
batched pickaxe, anchor lists and pointers.

Imported by the tools in this folder. Python 3.9 or later and git. Not run on its own.

Batching: git is never started once per record. Per checkout there is one long-running `git cat-file --batch` (file text,
sha resolution), one `git name-rev` per group of commits (first-release candidates), one `git rev-list <release> ^<previous release>`
per release a candidate names, and one `git log -p` per pickaxe question set (the history of the union of the paths is read once
and each needle is counted in the added and removed lines).

The plug-in .claude/skills/corpus-<fs>/scripts/plugin.py (in the format's skill) is optional (a spec-only format needs none): load_plugin returns an empty namespace without
it, and each tool falls back to its documented defaults. Only tools that ask release questions (change-points.py) need `TREES`
(need_trees); the cut-off of each tree comes from catalog/<fs>/sources.json (`survey.cutoff.<tree>`) when present, else the plug-in.

Work files (regenerated each run, git-ignored) live in <repo>/.corpus-work/<fs>/, the repository being two levels above
catalog/<fs>: work_dir and lists_dir give the paths, list_files the lists of one kind (on-disk, recipe, invariant).
"""
import importlib.util
import json
import os
import re
import subprocess
import sys
import types
from pathlib import Path

HERE = Path(__file__).resolve().parent
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
COMMIT = re.compile(r"^(?:commit\s+)?([0-9a-f]{7,40})(?:\s|$)")


class Fail(Exception):
    pass


def load_plugin(fs):
    """.claude/skills/corpus-<fs>/scripts/plugin.py as a module, or an empty namespace when the format has none. When it defines TREES, each tree is
    {"re": release-tag regex, "prefix": text written before a tag of the tree in a release string ("" for exactly one tree, the
    primary one), "cutoff": default cut-off tag}, optionally "name_rev_refs" / "name_rev_exclude" (globs for `git name-rev`) and
    "cache" (source-cache folder when it differs from the tree name). Every other name is optional; each tool's header lists the
    names it uses and their defaults."""
    skills = Path(os.environ.get("CORPUS_PLUGINS") or HERE.parents[2] / ".claude" / "skills")   # CORPUS_PLUGINS: tests only
    path = skills / f"corpus-{fs}" / "scripts" / "plugin.py"
    if not path.is_file():
        return types.SimpleNamespace()
    if str(HERE) not in sys.path:
        sys.path.insert(0, str(HERE))
    spec = importlib.util.spec_from_file_location(f"corpus_plugin_{fs}", path)
    mod = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(mod)
    except Exception as e:      # a broken plug-in is a one-line error, not a traceback
        raise Fail(f"{path}: cannot load: {type(e).__name__}: {e}")
    trees = getattr(mod, "TREES", None)
    if trees is not None:
        if not isinstance(trees, dict) or not trees:
            raise Fail(f"{path}: TREES must be a non-empty dict")
        if sum(1 for c in trees.values() if c.get("prefix", "") == "") != 1:
            raise Fail(f"{path}: exactly one tree must have the empty prefix (the primary tree)")
    return mod


def need_trees(plugin, fs, tool):
    if not getattr(plugin, "TREES", None):
        raise Fail(f"{tool} asks release questions of git trees: it needs TREES in .claude/skills/corpus-{fs}/scripts/plugin.py")
    return plugin.TREES


def corpus_root():
    return Path(os.environ.get("CORPUS_SRC") or Path.home() / ".cache" / "corpus-src")


def cache_name(source):
    if source.get("repo"):
        return source["name"]   # as fetch-sources.sh names it, whatever the repository is called
    return source["name"].lower()


def read_sources(catalog):
    data = json.loads((Path(catalog) / "sources.json").read_text(encoding="utf-8"))
    return data.get("sources", data) if isinstance(data, dict) else data


def read_survey(catalog):
    """The `survey` object of catalog/<fs>/sources.json ({"cutoff": {tree: tag}, "releases": [...]}), or {}."""
    path = Path(catalog) / "sources.json"
    data = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else None
    survey = data.get("survey") if isinstance(data, dict) else None
    return survey if isinstance(survey, dict) else {}


def work_dir(catalog):
    """<repo>/.corpus-work/<fs> for catalog/<fs> (the repository is two levels above the catalog folder)."""
    c = Path(catalog).resolve()
    return c.parent.parent / ".corpus-work" / c.name


def lists_dir(catalog, kind):
    """The folder of the anchor or invariant lists of one kind: on-disk, recipe or invariant."""
    return work_dir(catalog) / "lists" / kind


def list_files(folder):
    """The *.tsv lists in folder; Fail when there are none (they are regenerated each run, not committed)."""
    folder = Path(folder)
    files = sorted(folder.glob("*.tsv")) if folder.is_dir() else []
    if not files:
        raise Fail(f"{folder}: no lists; run the extract scripts first")
    return files


def run(repo, *args, data=None):
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, input=data, creationflags=NO_WINDOW)


def vkey(tag):
    return tuple(int(x) for x in re.findall(r"\d+", tag or ""))


class Batch:
    """One `git cat-file --batch` process per checkout."""

    def __init__(self, repo):
        self.repo = repo
        self.proc = subprocess.Popen(["git", "-C", str(repo), "cat-file", "--batch"], stdin=subprocess.PIPE,
                                     stdout=subprocess.PIPE, creationflags=NO_WINDOW)

    def get(self, spec):
        """(bytes, type, oid) or None."""
        if any(c.isspace() for c in spec):
            p = run(self.repo, "rev-parse", "-q", "--verify", spec)
            if p.returncode:
                return None
            spec = p.stdout.decode().strip()
        self.proc.stdin.write(spec.encode("utf-8") + b"\n")
        self.proc.stdin.flush()
        header = self.proc.stdout.readline()
        if not header:
            raise Fail(f"git cat-file --batch stopped in {self.repo}")
        parts = header.split()
        if len(parts) != 3 or parts[1] in (b"missing", b"ambiguous"):
            return None
        data = self.proc.stdout.read(int(parts[2]))
        self.proc.stdout.read(1)
        return data, parts[1].decode(), parts[0].decode()

    def close(self):
        try:
            self.proc.stdin.close()
            self.proc.wait(timeout=10)
        except Exception:
            self.proc.kill()


class Git:
    """Release questions for the trees of one format."""
    vkey = staticmethod(vkey)

    def __init__(self, plugin, catalog=None, src_root=None):
        self.plugin = plugin
        self.root = Path(src_root) if src_root else corpus_root()
        self.trees = {t: dict(c) for t, c in plugin.TREES.items()}
        if catalog:
            for t, c in (read_survey(catalog).get("cutoff") or {}).items():
                if t in self.trees and isinstance(c, str):
                    self.trees[t]["cutoff"] = c
        self._repo, self._batch, self._tags, self._ranges, self._first, self._text, self._rel = {}, {}, {}, {}, {}, {}, {}

    def repo(self, tree):
        if tree not in self._repo:
            base = self.root / self.trees[tree].get("cache", tree)
            dirs = sorted((d for d in base.iterdir() if (d / ".git").exists()), key=lambda d: d.name, reverse=True) \
                if base.is_dir() else []
            if not dirs:
                raise Fail(f"no git checkout under {base}")
            self._repo[tree] = dirs[0]
        return self._repo[tree]

    def batch(self, tree):
        if tree not in self._batch:
            self._batch[tree] = Batch(self.repo(tree))
        return self._batch[tree]

    def close(self):
        for b in self._batch.values():
            b.close()

    def git(self, tree, *args):
        p = run(self.repo(tree), *args)
        return p.returncode, p.stdout.decode("utf-8", "replace")

    def show(self, tree, rev, path):
        """text of rev:path, or None (cached)"""
        k = (tree, rev, path)
        if k not in self._text:
            got = self.batch(tree).get(f"{rev}:{path}")
            self._text[k] = got[0].decode("utf-8", "replace") if got and got[1] == "blob" else None
        return self._text[k]

    def resolve(self, tree, sha):
        got = self.batch(tree).get(f"{sha}^{{commit}}")
        return got[2] if got else None

    def tag_info(self, tree):
        """{tag: commit date unix}"""
        if tree not in self._tags:
            rc, out = self.git(tree, "for-each-ref", "refs/tags",
                               "--format=%(refname:short)\t%(committerdate:unix)\t%(*committerdate:unix)")
            if rc:
                raise Fail(f"git for-each-ref failed in {self.repo(tree)}")
            d = {}
            for line in out.splitlines():
                n, c, a = (line.split("\t") + ["", ""])[:3]
                d[n] = int(a or c or 0)
            self._tags[tree] = d
        return self._tags[tree]

    def releases(self, tree):
        """the release tags in version order (sorted once per tree; a copy, so callers may change it)"""
        if tree not in self._rel:
            rx = re.compile(self.trees[tree]["re"])
            rel = sorted((t for t in self.tag_info(tree) if rx.match(t)), key=vkey)
            self._rel[tree] = (rel, {t: i for i, t in enumerate(rel)})
        return list(self._rel[tree][0])

    def cutoff(self, tree):
        return self.trees[tree]["cutoff"]

    def fmt_release(self, tree, tag):
        """catalog string for a release tag; pre-cut-off tags collapse to '<= <prefix><cut-off>'"""
        if tag is None:
            return None
        p = self.trees[tree].get("prefix", "")
        if vkey(tag) <= vkey(self.cutoff(tree)):
            return "<= " + p + self.cutoff(tree)
        return p + tag

    def prev_release(self, tree, tag):
        self.releases(tree)
        rel, at = self._rel[tree]
        i = at[tag]                      # KeyError where list.index raised ValueError: not a release tag
        return rel[i - 1] if i else None

    def _range(self, tree, tag):
        """set of full shas in <tag> ^<previous release> (one rev-list per release)"""
        if (tree, tag) not in self._ranges:
            prev = self.prev_release(tree, tag)
            rc, out = self.git(tree, "rev-list", tag + "^{commit}", *(["^" + prev + "^{commit}"] if prev else []))
            if rc:
                raise Fail(f"git rev-list {tag} failed in {self.repo(tree)}")
            self._ranges[(tree, tag)] = set(out.split())
        return self._ranges[(tree, tag)]

    def first_releases(self, tree, shas):
        """{sha: (first release tag or None, previous release or None)}. Candidates from one `git name-rev` over the release tags;
        each is verified against `rev-list <release> ^<previous release>` and walked back while the commit is already in the
        previous release. A pre-cut-off release is kept as named (it collapses to '<= cut-off')."""
        want = [s for s in dict.fromkeys(shas) if s and (tree, s) not in self._first]
        full = {s: self.resolve(tree, s) for s in want}
        for s in want:
            if not full[s]:
                self._first[(tree, s)] = (None, None)
        todo = sorted({f for f in full.values() if f})
        ordered = self.releases(tree)
        rel = set(ordered)
        refs = [f"--refs={g}" for g in self.trees[tree].get("name_rev_refs", ["refs/tags/*"])]
        excl = [f"--exclude={g}" for g in self.trees[tree].get("name_rev_exclude", [])]
        named = {}
        for i in range(0, len(todo), 400):
            chunk = todo[i:i + 400]
            p = run(self.repo(tree), "name-rev", "--name-only", *refs, *excl, *chunk)
            lines = p.stdout.decode("utf-8", "replace").splitlines()
            if p.returncode or len(lines) != len(chunk):
                raise Fail(f"git name-rev failed in {self.repo(tree)}: {p.stderr.decode('utf-8', 'replace')[:200]}")
            for sha, name in zip(chunk, lines):
                name = re.sub(r"^tags/", "", re.sub(r"[~^].*$", "", name.strip()))
                named[sha] = None if name in ("", "undefined") else name
        cut = vkey(self.cutoff(tree))
        release_of = getattr(self.plugin, "release_of_tag", default_release_of_tag)
        for s in want:
            f = full[s]
            if not f:
                continue
            cand = named.get(f)
            if cand is not None and cand not in rel:
                cand = release_of(tree, cand, ordered)
            if cand is None:
                self._first[(tree, s)] = (None, None)
                continue
            if vkey(cand) > cut:
                i = ordered.index(cand)
                while i > 0 and vkey(ordered[i]) > cut and f not in self._range(tree, ordered[i]):
                    i -= 1
                cand = ordered[i]
            self._first[(tree, s)] = (cand, self.prev_release(tree, cand))
        return {s: self._first.get((tree, s), (None, None)) for s in shas}

    def log_info(self, tree, shas, fmt="%h %cs %s"):
        """{sha: formatted line} from one `git log --no-walk` process"""
        shas = [s for s in dict.fromkeys(shas) if s]
        if not shas:
            return {}
        rc, out = self.git(tree, "log", "--no-walk=unsorted", "--format=%H\t" + fmt, *shas)
        res = {}
        for line in out.splitlines():
            h, _, rest = line.partition("\t")
            res[h] = rest
        return {s: next((v for h, v in res.items() if h.startswith(s)), "") for s in shas}

    def pickaxe(self, tree, needles, paths, rng=None, regex=True, paths_of=None):
        """{needle: [full sha, ...] oldest first}: commits that change the number of matches of the needle in a file under paths.
        One `git log -p -U0` over the union of paths. needles is a list, or a dict {key: pattern}. A needle is a Python regex (regex=True) or a literal. paths_of (optional)
        limits a needle to its own paths ({needle: [path or directory/]}), so questions about different files share one process."""
        pats = needles if isinstance(needles, dict) else {n: n for n in needles}
        comp = {n: re.compile(p if regex else re.escape(p)) for n, p in pats.items()}
        paths_of = paths_of or {}

        def under(n, f):
            ps = paths_of.get(n)
            return ps is None or any(f == p or (p.endswith("/") and f.startswith(p)) or f.startswith(p.rstrip("/") + "/")
                                     for p in ps)
        out = {n: [] for n in needles}
        if not comp:
            return out
        anyrx = re.compile("|".join(f"(?:{c.pattern})" for c in comp.values()))
        args = ["log", "--reverse", "--no-renames", "--no-color", "-p", "-U0", "--format=%x01%H"] + ([rng] if rng else []) + \
               ["--"] + list(paths)
        proc = subprocess.Popen(["git", "-C", str(self.repo(tree)), *args], stdout=subprocess.PIPE, creationflags=NO_WINDOW)
        cur, counts, fname = None, {}, None

        def flush():
            for (n, f), (a, r) in counts.items():
                if a != r and under(n, f) and (not out[n] or out[n][-1] != cur):
                    out[n].append(cur)

        for raw in proc.stdout:
            line = raw.decode("utf-8", "replace").rstrip("\n")
            if line.startswith("\x01"):
                flush()
                cur, counts, fname = line[1:].strip(), {}, None
            elif line.startswith("diff --git "):
                fname = line.split(" b/", 1)[-1] if " b/" in line else line
            elif line.startswith("+++ ") or line.startswith("--- "):
                continue
            elif line[:1] in ("+", "-") and anyrx.search(line, 1):
                for n, c in comp.items():
                    k = len(c.findall(line, 1))
                    if k:
                        a, r = counts.get((n, fname), (0, 0))
                        counts[(n, fname)] = (a + k, r) if line[0] == "+" else (a, r + k)
        flush()
        if proc.wait():
            raise Fail(f"git log -p failed in {self.repo(tree)}")
        return out

    def added_files(self, tree, paths_by_key):
        """{key: [full sha oldest first]}: commits adding any of the key's paths; one `git log --diff-filter=A` per tree"""
        allp = sorted({p for ps in paths_by_key.values() for p in ps})
        rc, out = self.git(tree, "log", "--reverse", "--no-renames", "--diff-filter=A", "--name-only", "--format=%x01%H", "--", *allp)
        res = {k: [] for k in paths_by_key}
        cur = None
        for line in out.splitlines():
            if line.startswith("\x01"):
                cur = line[1:].strip()
            elif line.strip():
                for k, ps in paths_by_key.items():
                    if any(line == p or (p.endswith("/") and line.startswith(p)) for p in ps) and (not res[k] or res[k][-1] != cur):
                        res[k].append(cur)
        return res

    def commits_touching(self, tree, paths, rng):
        rc, out = self.git(tree, "log", "--topo-order", "--reverse", "--format=%H", rng, "--", *paths)
        return out.split()


def default_release_of_tag(tree, tag, releases):
    """A pre-release tag stands for its release (v6.1-rc3 -> v6.1); anything else is no release."""
    base = re.sub(r"-(?:rc\d+|WIP.*)$", "", tag)
    for cand in (base, base + ".0"):
        if cand in releases:
            return cand
    return None


def read_jsonl(path):
    out = []
    with open(path, encoding="utf-8") as fh:
        for n, line in enumerate(fh, 1):
            if line.strip():
                try:
                    out.append(json.loads(line))
                except json.JSONDecodeError as e:
                    raise Fail(f"{path}:{n}: not JSON ({e})")
    return out


# ---- anchor and invariant lists (.corpus-work/<fs>/lists/on-disk, recipe, invariant)
def read_list(path):
    """(header, [(line number, {column: value})]) of one list; every list has item, group, value and key, and key is the full
    `item|group|value` the maps and checks join on."""
    lines = Path(path).read_text(encoding="utf-8-sig").splitlines()
    if not lines:
        raise Fail(f"{path}: empty")
    header = lines[0].split("\t")
    missing = [c for c in ("item", "group", "value", "key") if c not in header]
    if missing:
        raise Fail(f"{path}: header lacks {', '.join(missing)}")
    rows = []
    for n, line in enumerate(lines[1:], 2):
        if not line.strip():
            continue
        row = dict(zip(header, line.split("\t") + [""] * len(header)))
        if row["key"] != f"{row['item']}|{row['group']}|{row['value']}":
            raise Fail(f"{path}:{n}: key {row['key']!r} is not item|group|value")
        rows.append((n, row))
    return header, rows


# ---- pointers: [source:]path:line[-line][@tag] | <source> <section> | commit | anchor key
LOC = re.compile(r"^(?:([^\s:/]+):)?([^\s:]+):(\d+)(?:-(\d+))?(?:@(\S+))?$")


def parse_pointer(text):
    """{"kind": "file", "source", "path", "first", "last", "tag"} | {"kind": "commit", "sha"} | {"kind": "anchor"} |
    {"kind": "other", "text"} (a spec section or anything else; the caller decides with the source names)."""
    text = (text or "").strip()
    if text.startswith("commit "):
        text = text[7:].strip()
    word = text.split(None, 1)[0] if text else ""
    m = COMMIT.match(word)
    if m and re.fullmatch(r"[0-9a-f]{7,40}", word):
        return {"kind": "commit", "sha": word}
    if "|" in word:
        return {"kind": "anchor", "key": word}
    m = LOC.match(word)
    if m:
        first = int(m.group(3))
        return {"kind": "file", "source": m.group(1), "path": m.group(2), "first": first,
                "last": int(m.group(4)) if m.group(4) else first, "tag": m.group(5)}
    return {"kind": "other", "text": text}


def pinned(source):
    revs = source.get("revisions") or []
    return source.get("tag") or source.get("version") or (revs[-1].get("version") if revs else None)


def source_paths(source):
    revs = source.get("revisions") or []
    return source.get("paths") or (revs[-1].get("paths") if revs else None) or []


class SourceText:
    """Text of source files at their pinned tag (or another tag): document sources from <root>/<cache name>/<version>/, git sources
    through one `git cat-file --batch` per checkout."""

    def __init__(self, sources, root=None):
        self.sources = [s for s in sources if isinstance(s, dict) and s.get("name") and s.get("kind") != "observed"]
        self.root = Path(root) if root else corpus_root()
        self.batches, self._text, self._lines = {}, {}, {}

    def named(self, name):
        return [s for s in self.sources if name and name.lower() in (s["name"].lower(), cache_name(s).lower())]

    def text(self, source, path, tag=None):
        """the file's text, or None; cached per (source, tag, path), so many pointers into one file read it once"""
        tag = str(tag or pinned(source))
        k = (cache_name(source), tag, path)
        if k not in self._text:
            self._text[k] = self._read(k[0], tag, path)
        return self._text[k]

    def lines(self, source, path, tag=None):
        """the text split at "\\n" only, as Read and grep count lines (splitlines() also breaks at the form feeds of a PDF text), cached the same way, or None"""
        k = (cache_name(source), str(tag or pinned(source)), path)
        if k not in self._lines:
            text = self.text(source, path, tag)
            self._lines[k] = None if text is None else text.removesuffix("\n").split("\n")
        return self._lines[k]

    def _read(self, name, tag, path):
        base = self.root / name
        direct = base / tag / path
        if direct.is_file():
            return direct.read_text(encoding="utf-8", errors="replace")
        for repo in (sorted(d for d in base.iterdir() if (d / ".git").exists()) if base.is_dir() else []):
            if repo not in self.batches:
                self.batches[repo] = Batch(repo)
            got = self.batches[repo].get(f"{tag}:{path}")
            if got and got[1] == "blob":
                return got[0].decode("utf-8", "replace")
        return None

    def close(self):
        for b in self.batches.values():
            b.close()
