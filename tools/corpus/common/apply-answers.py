#!/usr/bin/env python3
"""Turns the settled answers of a format's cases into rows of catalog/<format>/expect.tsv, and the blocks that follow from them.

Usage:
    python tools/corpus/common/apply-answers.py <format> ANSWERS.jsonl ... [--root DIR] [--store DIR ...] [--report FILE] [--write]

--root     the checkout with catalog/<format> and images/<format> (default: this one)
--store    more folders with the listings and tallies, plain or .zst
--report   write the report to this file too
--write    write expect.tsv and the blocks of the fixtures it is about; without it nothing is changed

A line of ANSWERS is {"format", "case", "answer": {outcome, basis, rows: [{fixture, key, value}], not_compared, script, decided_by, disk_ok}}. The
last answer of a case counts. A case whose outcome is `open` gets no row. An answer is taken whole or refused whole:
- values take the listing's form: no path in a line, content as {"sha256", "holes"}, nothing that the listing says already. A line for an object
  that the listing has becomes corrections of its fields;
- a `*` row is about the fixtures made for the case. The others that contain it and show what was corrected are reported, for a person;
- `lenient` is a list of changes like `right`, on top of it. `paths` is the list of the objects that fail;
- a volume that has to be refused has corrections only where the answer is lenient there; others are left out and reported;
- a content without a hash is computed when the answer names the generator's identity and the build log says the rest.
  Else it is left out and reported: the reader's content is then not compared there;
- `not_compared` gives rows of that key, but none for a field of not-compared.tsv. What names no field of the listing is reported and gives none;
- each block is derived with the new rows before anything is written, and an answer that makes one inconsistent is refused.
New rows replace the older ones of the same fixture, case and key; a `*` row those of each fixture, and `right`, `not_compared` and `open` those of the case.

Exit 0; 1 with a refused answer; 2 when it could not run. Python 3.9+, standard library only (the schema check needs jsonschema)."""
import argparse
import collections
import fnmatch
import functools
import hashlib
import json
import re
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import content  # noqa: E402
import casebook  # noqa: E402
import expect  # noqa: E402
import fixturelib as fl  # noqa: E402

COLUMNS = ("fixture", "case", "key", "value", "why")
TYPES = ("file", "dir", "symlink", "chardev", "blockdev", "fifo", "socket", "other")
SAID = {"directory": "dir", "folder": "dir", "regular file": "file", "regular": "file", "symbolic link": "symlink"}   # an answer's word: the listing's
TIMES = ["mtime", "atime", "ctime", "btime"]
TEXTS = ("edit", "form", "holds", "mistake")
BLOCK = 4096          # a hole of this size is one in every listing; a smaller gap may be stored as zeros
LARGEST = 1 << 30     # bytes of a content that is computed
MANY = 20             # a list of more lines than this that say the same is told as a number
FILL = re.compile(r"placeholder|\bfill(ed|s|ing)?\b", re.I)   # an answer's text says that a null of its rows stands for a value
UNKNOWN = object()    # a value that the answer leaves open
PATH = re.compile(r'\{"path": ("(?:[^"\\]|\\.)*")')


class Refused(Exception):
    """(reason, detail): why an answer gives no rows."""


def dumped(value):
    """JSON in one line of a table: half of a UTF-16 pair and the other line ends of Unicode stay escapes."""
    return re.sub("[\ud800-\udfff\x7f-\x9f\u2028\u2029]", lambda m: f"\\u{ord(m[0]):04x}", json.dumps(value, ensure_ascii=False))


def parsed(value):
    """An answer's value: some give a list or an object as text."""
    if isinstance(value, str) and value[:1] in '[{"':
        try:
            return json.loads(value)
        except ValueError:
            pass
    return value


def listed(value, key):
    value = parsed(value)
    value = [value] if isinstance(value, dict) else value
    if not isinstance(value, list) or not all(isinstance(x, dict) and isinstance(x.get("path"), str) for x in value):
        raise Refused(f"`{key}` is no list of objects", str(value)[:120])
    return value


def repeats(value, shown, field):
    if value is None or shown is None:
        return value is shown
    return expect.same(value, shown, True) if field == "content" else value == shown


# ---- the fixtures --------------------------------------------------------------------------------------------------------------

class Fixture:
    def __init__(self, path, stores):
        self.path, self.slug, self.folders = path, path.name.removesuffix(".manifest.json"), [path.parent, *stores]
        self.manifest = fl.load_json(path)
        self.entries = {e["id"]: e for e in self.manifest.get("expect", {}).get("cases", [])}
        self.view, self._tally = None, None

    @functools.cached_property
    def build(self):
        return fl.load_json(self.path.parent / f"{self.slug}.build.json")

    @property
    def tally(self):
        """The cases of the tally: those that the disk contains. {} when there is none; Fatal when it is not found."""
        if self._tally is None:
            chunks = [expect.sidecar(t, self.folders) for t in self.manifest.get("tally") or []]
            if None in chunks:
                raise fl.Fatal(f"{self.slug}: its tally is not found, or not the manifest's")
            self._tally = expect.tallied_cases(chunks[0]) if chunks else {}
        return self._tally

    def load(self, paths):
        """Read the listing, and keep the lines of these paths."""
        paths, self.shown = {"/", *paths}, {}
        v, kept = self.manifest["views"][0], self.shown
        chunks = expect.sidecar(v, self.folders)
        if chunks is None:
            raise fl.Fatal(f"{v['file']} is not found, or not the manifest's")

        def lines():
            for n, raw in enumerate(expect.split_lines(chunks)):
                m = PATH.match(raw) if n else None
                path = json.loads(m[1]) if m else None
                if n == 0:
                    kept["volume"] = [expect.record(json.loads(raw))]
                elif path in paths or path is None:
                    line = json.loads(raw)
                    kept.setdefault(line.get("path"), []).append(line)
                yield (raw + "\n").encode()
        self.view = expect.Listing(lines())

    def look_up(self, paths):
        """{path: [line]} of these paths, without reading the rest."""
        chunks, kept = expect.sidecar(self.manifest["views"][0], self.folders), {}
        for n, raw in enumerate(expect.split_lines(chunks) if chunks is not None else []):
            m = PATH.match(raw) if n else None
            if n == 0:
                kept["volume"] = [expect.record(json.loads(raw))]
            elif m and json.loads(m[1]) in paths:
                kept.setdefault(json.loads(m[1]), []).append(json.loads(raw))
        return kept

    def written(self):
        """{identity: (seed, stream, size or None, [(offset, length)])} of what the build log puts into files, with content.py
        or with a tool that writes the same bytes with direct I/O."""
        out, build = {}, self.build
        for e in fl.log_runs(build):
            argv = [str(a).replace("$SEED", fl.content_seed(build, self.slug)) for a in fl.entry_argv(e)]
            if not {"write", "write-direct"} & set(argv) or "--identity" not in argv or e.get("exit") != 0:
                continue
            said = {a: argv[n + 1] for n, a in enumerate(argv[:-1]) if a.startswith("--")}
            try:
                parts = [tuple(map(int, p.split(":"))) for p in said["--ranges"].split(",")] if "--ranges" in said else [(int(said.get("--offset", 0)), int(said["--size"]))]
                new = (said["--seed"], int(said.get("--stream", 1)), None if "--ranges" in said or "--offset" in said else parts[0][1], parts)
            except (KeyError, ValueError):
                continue
            old = out.get(said["--identity"])
            if old and new[2] is None and old[:2] == new[:2]:
                new = (*new[:2], None, [*old[3], *parts])
            out[said["--identity"]] = new
        return out


# ---- contents ------------------------------------------------------------------------------------------------------------------

def hashed(seed, stream, identity, parts, size):
    """The content in the listing's form of a file with these parts (offset, length, place in the identity's stream); None when that is not certain."""
    at, holes, digest = 0, [], hashlib.sha256()
    if size > LARGEST:
        return None
    for off, length, place in [*sorted(set(parts)), (size, 0, 0)]:
        length = min(length, size - off)
        if off < at or length < 0:
            return None
        if off > at:
            if at % BLOCK or off % BLOCK and off != size:
                return None
            holes.append([at, off - at])
        digest.update(content.stream(seed, identity, place, length, stream))
        at = off + length
    return {"sha256": digest.hexdigest(), "holes": holes}


def computed(fixture, path, value, size, script):
    """The content that an answer leaves to be computed; None when its text does not make it certain."""
    if size == 0:
        return {"sha256": hashlib.sha256().hexdigest(), "holes": []}
    ranges = value.get("ranges") if isinstance(value, dict) else None
    if ranges:
        parts = [r for r in ranges if r.get("kind") == "content" and {"seed", "identity", "offset", "length"} <= r.keys()]
        one = {(r["seed"], r.get("stream", 1), r["identity"]) for r in parts}
        if len(one) != 1 or any(r.get("kind") != "zero" for r in ranges if r not in parts):
            return None
        seed, stream, identity = one.pop()
        end = max(r["offset"] + r["length"] for r in ranges)
        return hashed(seed, stream, identity, [(r["offset"], r["length"], r.get("at", r["offset"])) for r in parts], end) if size in (None, end) else None
    log = fixture.written()
    mentions = lambda i: re.search(r"(identity|streams?)( of|:|=)? *[\"'`]?" + re.escape(i) + r"(?![\w/]|\.\w)", script)  # noqa: E731
    named = [i for i in log if mentions(i)]
    if path in log and (path in named or re.search(r"own path|the file's path|<path below the mount>", script)):
        named = [path]
    fits = lambda i: size in (None, log[i][2] or max(o + n for o, n in log[i][3])) or log[i][2] is None  # noqa: E731
    named = [i for i in named if fits(i)]
    if len(named) == 1:
        seed, stream, whole, parts = log[named[0]]
        if whole is None and any("log-append" in map(str, fl.entry_argv(e)) for e in fl.log_runs(fixture.build)):
            return None   # the edited log may move the parts of a file with holes
        return hashed(seed, stream, named[0], [(o, n, o) for o, n in parts], size or whole) if size or whole else None
    return None


# ---- one answer ----------------------------------------------------------------------------------------------------------------

class Answer:
    def __init__(self, case, answer, fixtures, fields, skip, report):
        self.case, self.answer, self.fixtures, self.fields, self.report = case, answer, fixtures, fields, report
        self.skip = skip      # the format's fields that are never compared
        self.script = answer.get("script") or ""
        self.made = {s for s, f in fixtures.items() if case in f.entries}   # the fixtures that were made for the case

    def rows(self):
        """[(fixture, key, value as text)], or Refused."""
        a = self.answer
        if a.get("basis") not in expect.BASES:
            raise Refused("no basis", str(a.get("basis")))
        if not self.made:
            raise Refused("no fixture was made for the case", self.case)
        by_key = collections.defaultdict(dict)
        for r in a.get("rows") or []:
            if r["fixture"] in by_key[r["key"]]:
                raise Refused("two rows for one fixture and key", f"{r['fixture']} {r['key']}")
            if r["fixture"] != "*" and r["fixture"] not in self.fixtures:
                raise Refused("no such fixture", r["fixture"])
            if r["key"] not in ("open", "right", "lenient", "paths", "result", "basis", *TEXTS):
                raise Refused("no such key", r["key"])
            by_key[r["key"]][r["fixture"]] = r["value"]
        out = [("*", "basis", a["basis"])]
        self.said = {k: dict(by_key[k]) for k in ("lenient", "result")}
        self.open = self.each(by_key.pop("open", {}), self.opening)
        out += self.collapsed("open", self.open)
        self.right = self.each(by_key.pop("right", {}), self.corrections)
        out += self.collapsed("right", self.right)
        lenient = self.each(by_key.pop("lenient", {}), self.changes)
        if lenient.keys() - self.made:
            raise Refused("a fixture that was not made for the case has no entry", f"{min(lenient.keys() - self.made)} lenient")
        out += self.collapsed("lenient", lenient, True)
        out += self.collapsed("not_compared", {s: self.not_compared(s) for s in self.made})
        for slug, value in by_key.pop("paths", {}).items():
            value = parsed(value)
            if slug != "*" and slug not in self.made or not isinstance(value, list) or not value or not all(isinstance(x, str) for x in value):
                raise Refused("no list of paths", f"{slug} {value}"[:120])
            out.append((slug, "paths", dumped(value)))
        by_key.pop("basis", None)
        for key, rows in by_key.items():
            for slug, value in rows.items():
                if slug != "*" and slug not in self.made:
                    raise Refused("a fixture that was not made for the case has no entry", f"{slug} {key}")
                if not isinstance(value, str) or key == "result" and value not in casebook.RESULTS:
                    raise Refused(f"no value for `{key}`", str(value)[:80])
                out.append((slug, key, expect.one_line(value)))
        return out

    def each(self, rows, make):
        """{fixture: value} of a key of the block: a `*` row is about every disk made for the case."""
        return {s: make(s, value) for row, value in sorted(rows.items()) for s in (sorted(self.made - set(rows)) if row == "*" else [row])}

    def collapsed(self, key, values, empty=False):
        """One `*` row where all the disks made for the case have the same value, and a row for each other disk."""
        texts = {s: v if isinstance(v, str) else dumped(v) for s, v in values.items() if v or empty}
        if self.made <= texts.keys() and len({texts[s] for s in self.made}) == 1:
            texts = {"*": texts[min(self.made)], **{s: t for s, t in texts.items() if s not in self.made}}
        return [(s, key, t) for s, t in sorted(texts.items())]

    def opening(self, slug, value):
        if value not in ("ok", "refuses", "unlisted"):
            raise Refused("no word for `open`", f"{slug} {value}")
        return value if value != ("ok" if self.fixtures[slug].view.opens else "refuses") else None

    def word(self, slug):
        return self.open.get(slug) or ("ok" if self.fixtures[slug].view.opens else "refuses")

    def lenient(self, slug):
        """Whether the answer lets a reader open a volume that has to be refused."""
        entry = self.fixtures[slug].entries.get(self.case, {})
        said = {k: rows.get(slug, rows.get("*") if slug in self.made else None) for k, rows in self.said.items()}
        return said["lenient"] is not None or "lenient" in entry or (said["result"] or entry.get("result")) == "reads-as-valid"

    def counts(self, slug):
        """Whether the listing says anything: a volume that every reader has to refuse has none."""
        return self.word(slug) != "refuses" or self.lenient(slug)

    def left_out(self, slug, x, what):
        self.report.lost[f"{what}, left out"].append(f"{self.case}: {slug} {x['path']}{' ' + x['field'] if 'field' in x else ''}")

    # ---- values

    def value(self, slug, path, field, value, line):
        """A value in the listing's form. line: what else is known of the object."""
        if field not in self.fields:
            raise Refused("no such field in the listings", f"{slug} {path}: {field}")
        if field == "type" and value is not None:
            value = SAID.get(value, value)
            if value not in TYPES:
                raise Refused("no such type", f"{path}: {value}")
        if field == "owner" and value is not None and not (isinstance(value, dict) and value.keys() == {"uid", "gid"}):
            raise Refused("an owner is no uid and gid", f"{path}: {value}")
        if value is None and field not in ("errors", "content") and FILL.search(self.script) or field == "xattrs" and isinstance(value, dict) and any(
                isinstance(v, dict) and v.get("bytes") is not None and v.get("sha256") is None for v in value.values()):
            self.report.hash(self.case, slug, f"{path}: {field}", self.script)
            return UNKNOWN
        if field == "mode_octal" and isinstance(value, str) and re.fullmatch("1[0-7]{5}", value):
            value = "0" + value
        if field == "mode_octal" and isinstance(value, str) and re.fullmatch("0?[0-7]{1,4}", value):
            raise Refused("a mode without the file type's bits", f"{slug} {path}: {value}")
        if field != "content" and path != "volume":
            wrong = self.report.schema_errors(field, value)
            if wrong:
                raise Refused("a value that a listing cannot have", f"{slug} {path}: {wrong}")
        if field == "content":
            sha = value if isinstance(value, str) else value.get("sha256") if isinstance(value, dict) else None
            if sha is None:
                size = line.get("size")
                value = computed(self.fixtures[slug], path, value, size if isinstance(size, int) else None, self.script)
                if value is None:
                    self.report.hash(self.case, slug, f"{path}: content", self.script)
                    return UNKNOWN
                self.report.count["contents computed"] += 1
                return value
            if not re.fullmatch("[0-9a-f]{64}", sha):
                raise Refused("a content that is no SHA-256", f"{path}: {sha[:80]}")
            return {"sha256": sha, "holes": (value.get("holes") if isinstance(value, dict) else None) or []}
        return value

    def line(self, slug, path, line):
        """A line's fields that say something: null is not compared, and `errors` counts as null where it is not given."""
        line = {k: v for k, v in line.items() if k != "path"}
        if "sha256" in line:
            line["content"] = {"sha256": line.pop("sha256")}
        out = {k: self.value(slug, path, k, v, line) for k, v in line.items() if k != "content" and v is not None}
        if out.get("type") == "file" and not line.get("errors") or line.get("content") is not None:
            out["content"] = self.value(slug, path, "content", line.get("content"), line)
        return {k: v for k, v in out.items() if v is not None and v is not UNKNOWN}

    def changes(self, slug, value):
        """The `lenient` of one fixture: like `right`, against the listing with the corrections of `right`. An empty list says something too."""
        return self.corrections(slug, value, self.right_lines)

    def corrections(self, slug, value, lines_of=None):
        """The `right` of one fixture."""
        items, by_path = listed(value, "right"), collections.OrderedDict()
        for x in items:
            if sum(k in x for k in expect.FORMS) != 1 or ("value" in x) != ("field" in x) or "line" in x and not isinstance(x["line"], dict):
                raise Refused("a correction is neither a value, nor `absent`, nor `optional`, nor a line", dumped(x)[:120])
            if self.counts(slug):
                by_path.setdefault((x["path"], x.get("nth")), []).append(x)
            else:
                self.left_out(slug, x, "Corrections of a volume that every reader has to refuse")
        return [{"path": path, **({"nth": nth} if nth else {}), **y} for (path, nth), xs in by_path.items() for y in self.corrected(slug, path, xs, nth, lines_of)]

    def corrected(self, slug, path, items, nth=None, lines_of=None):
        """The corrections of one path; nth: of this one of its lines. lines_of: gives the lines that they change, else Linux's."""
        shown = lines_of(slug, path) if lines_of else self.fixtures[slug].shown.get(path, [])
        shown = shown[nth - 1:nth] if nth else shown
        marks, items = [{"path": path, "optional": True}] * any("optional" in x for x in items), [x for x in items if "optional" not in x]
        if marks and (nth or any("absent" in x for x in items)):
            raise Refused("an object that may be missing is one line of several, or absent", f"{slug} {path}")
        if marks:
            if not shown and not any("line" in x for x in items):
                raise Refused("an object that may be missing is not in the listing", f"{slug} {path}")
            return marks + (self.corrected(slug, path, items, nth, lines_of) if items else [])
        lines, fields = [x["line"] for x in items if "line" in x], {}
        if len(lines) > 1 or len(shown) > 1:
            raise Refused("two lines with one path", f"{slug} {path}")
        for x in items:
            if "field" in x and (x["field"] in fields and fields[x["field"]] != x["value"] or lines and lines[0].get(x["field"], x["value"]) not in (None, x["value"])):
                raise Refused("two values for one field", f"{slug} {path}: {x['field']}")
            fields.update({x["field"]: x["value"]} if "field" in x else {})
        if any("absent" in x for x in items) and (lines or fields):
            raise Refused("an object that is absent and has values", f"{slug} {path}")
        if not lines and not fields:
            if not shown and self.word(slug) != "ok":
                self.left_out(slug, items[0], "Objects to be absent where nothing is listed")
            return [{"path": path, "absent": True}] if shown else []
        if not shown:
            if not lines and self.word(slug) == "ok":
                raise Refused("a field of an object that the listing does not have", f"{slug} {path}")
            line = self.line(slug, path, {**(lines or [{}])[0], **fields})
            if not line:
                raise Refused("a line without a value", f"{slug} {path}")
            return [{"path": path, "line": line}]
        new = self.line(slug, path, lines[0]) if lines else {}
        if lines and shown[0].get("errors") and not lines[0].get("errors") and "errors" in lines[0]:
            new["errors"] = None
        for k, v in fields.items():
            value = None if k == "content" and v is None and fields.get("errors") else self.value(slug, path, k, v, {**shown[0], **fields})
            if value is not UNKNOWN:
                new[k] = value
            elif self.word(slug) == "ok" and shown[0].get(k) is not None:   # without the value, the listing's wrong one would stay right
                raise Refused("a right value that has to be filled in", f"{slug} {path}: {k}")
        for k in fields:
            if k != "errors" and new.get(k, 0) is None and shown[0].get(k) is None:
                self.report.lost["Fields that have to be null, and are in the listing: a reader's value is not compared"].append(f"{self.case}: {slug} {path} {k}")
        return [{"path": path, "field": k, "value": v} for k, v in new.items()
                if k in fields and k in self.skip or not repeats(v, shown[0].get(k), k)]   # a case about a field that the format leaves out: compared all the same

    def right_lines(self, slug, path):
        """What is right for a path: [line]."""
        shown = self.fixtures[slug].shown
        lines = expect.corrected({"right": self.right.get(slug, []), "open": self.word(slug)},
                                 [{"volume": shown["volume"][0]}, *(x for p, xs in shown.items() if p != "volume" for x in xs)])
        return [expect.record(lines[0])] if path == "volume" else [x for x in lines[1:] if x["path"] == path]

    # ---- what nothing defines

    def skipped(self, slug, path, field):
        """Whether the format's list says already that this field is not compared."""
        return (field in self.skip or {"path": path, "field": field} in self.skip) and not any(
            x["path"] == path and field in expect.stated(x) for x in self.right.get(slug, []))

    def not_compared(self, slug):
        """What `not_compared` gives for a fixture."""
        out = []
        for x in self.answer.get("not_compared") or []:
            if x.get("fixture", "*") not in ("*", slug):
                continue
            path = x.get("path")
            said = x.get("fields") or x.get("field") or []
            said = [said] if isinstance(said, str) else said
            names = [w.strip() for f in said for w in str(f).split(",")]
            names = [w for n in names for w in (TIMES if n == "times" else fnmatch.filter(sorted(self.fields), n) if "*" in n else [n])]
            left = [n for n in names if not self.skipped(slug, path, n)]
            self.report.count["fields that not-compared.tsv covers, left out"] += len(names) - len(left)
            if names and not left:
                continue
            names = left
            lines = self.right_lines(slug, path) if path and self.counts(slug) else []
            if "part" in x or not names or not path or not set(names) <= self.fields | {"name"} or not lines and self.word(slug) == "ok":
                self.report.vague.setdefault(self.case, dumped({k: v for k, v in x.items() if k != "why"})[:200])
                continue
            for n in names:
                y = {"path": path, **({"below": True} if x.get("below") else {}), **({"nth": x["nth"]} if "nth" in x else {}), "field": n}
                if expect.hides(y):
                    raise Refused("`not_compared` hides an answer", f"{slug} {path} {n}: {expect.hides(y)}")
                if y not in out and ("below" in y or n == "name" or any(line.get(n) is not None for line in lines)):
                    out.append(y)
        return out


# ---- all answers ---------------------------------------------------------------------------------------------------------------

class Report:
    def __init__(self):
        self.count, self.refused, self.hashes, self.vague, self.notes = collections.Counter(), {}, {}, {}, []
        self.lost = collections.defaultdict(list)   # {what: [where]}
        schemas = fl.Schemas()
        view = fl.load_json(schemas.folder / fl.SCHEMA_FILES["view"])
        self.entry = schemas.cls({**view["$defs"]["entryLine"], "$defs": view["$defs"]}) if schemas.available else None

    def schema_errors(self, field, value):
        """What the schema of a listing says against a value of an entry's field."""
        found = self.entry.iter_errors({"path": "/", "type": "file", field: value}) if self.entry else []
        return "; ".join(e.message[:150] for e in found)

    def hash(self, case, slug, path, script):
        self.hashes.setdefault(case, ([], expect.one_line(script)[:300]))[0].append(f"{slug} {path}")

    def text(self, answers, rows, title):
        by = collections.defaultdict(list)
        for case, (reason, detail) in sorted(self.refused.items()):
            by[reason].append(f"{case}: {detail}")
        outcomes = collections.Counter(a["outcome"] for a in answers.values())
        out = [title, "", f"answers {len(answers)} (" + ", ".join(f"{k} {n}" for k, n in outcomes.most_common()) + f"), refused {len(self.refused)}",
               f"rows {len(rows)} (" + ", ".join(f"{k} {n}" for k, n in collections.Counter(r[2] for r in rows).most_common()) + ")",
               *(f"{k}: {n}" for k, n in sorted(self.count.items()))]
        part = lambda name, lines: out.extend(["", f"## {name}: {len(lines)}", "", *(f"- {x}" for x in lines)] if lines else [])  # noqa: E731
        for reason, lines in sorted(by.items(), key=lambda x: -len(x[1])):
            part(f"Refused, {reason}", lines)
        part("Values that were not computed", [f"{c}: {', '.join(p[:3])}{f' and {len(p) - 3} more' if len(p) > 3 else ''}. The answer: {s}" for c, (p, s) in sorted(self.hashes.items())])
        more = FILL.pattern + r"|\bleft\b[^.]{0,30}\bout\b|could not|\badd (the|one|a)\b"
        part("The answer's text for a script asks for more than its rows say", [f"{c}: {expect.one_line(a['script'])[:300]}" for c, a in sorted(answers.items())
                                                                               if c not in self.refused and c not in self.hashes and re.search(more, a.get("script") or "", re.I)])
        part("Outcome open", [c for c, a in sorted(answers.items()) if a["outcome"] == "open"])
        part("The disk is not what the case needs (disk_ok false)", [f"{c}: {expect.one_line(a.get('disk_why') or '')}" for c, a in sorted(answers.items()) if a.get("disk_ok") is False])
        part("`not_compared` that names no field of the listing", [f"{c}: {x}" for c, x in sorted(self.vague.items()) if c not in self.refused])
        for what, lines in sorted(self.lost.items()):
            lines = [x for x in dict.fromkeys(lines) if x.split(":")[0] not in self.refused]
            if len(lines) > MANY:
                each = collections.Counter(x.split(":")[0] for x in lines)
                out.extend(["", f"## {what}: {len(lines)}", "", ", ".join(f"{c} {n}" for c, n in each.most_common(MANY)) + (f" and {len(each) - MANY} more cases" if len(each) > MANY else "")])
            else:
                part(what, lines)
        part("Notes", self.notes)
        return "\n".join(out) + "\n"


def read_answers(files, fs, report):
    """{case: answer}, the last one that a case has."""
    out, failed = {}, set()
    for f in files:
        for line in Path(f).read_text(encoding="utf-8").split("\n"):
            if not line.strip():
                continue
            x = json.loads(line)
            if x.get("format", fs) != fs:
                raise fl.Fatal(f"{f}: an answer of {x['format']}")
            if x.get("answer"):
                out[x["case"]] = x["answer"]
            else:
                failed.add(x["case"])
    report.notes += [f"{c}: no answer yet" for c in sorted(failed - out.keys())]
    return out


def merged(old, new):
    """The table's rows with the new ones, which replace those that they are about."""
    said = {(case, key): {r[0] for r in new if r[1:3] == (case, key)} for _, case, key, _, _ in new}
    whole = lambda r: r[2] in expect.WHOLE or "*" in said[r[1], r[2]] or r[0] in said[r[1], r[2]]  # noqa: E731
    return [r for r in old if (r[1], r[2]) not in said or not whole(r)] + new


def table_text(old_text, rows):
    comments = [x for x in old_text.split("\n") if x.startswith("# ")]
    return "\n".join([*comments, "\t".join(COLUMNS), *("\t".join(r) for r in rows)]) + "\n"


class Work:
    """The catalog and the fixtures of one format."""

    def __init__(self, fs, root, stores):
        self.catalog, self.images = root / "catalog" / fs, root / "images" / fs
        if not self.catalog.is_dir() or not self.images.is_dir():
            raise fl.Fatal(f"no catalog/{fs} and images/{fs} in {root}")
        self.table = self.catalog / "expect.tsv"
        self.text = self.table.read_text(encoding="utf-8") if self.table.is_file() else ""
        self.old = [tuple(r[k] for k in COLUMNS) for r in expect.table(self.table)]
        self.fixtures = {f.slug: f for f in (Fixture(p, stores) for p in sorted(self.images.glob("*.manifest.json")))}
        self.schemas = fl.Schemas()
        self.skip = [expect.skipped(r) for r in expect.table(self.catalog / "not-compared.tsv")]   # names, and {path or type, field}

    def load(self, answers):
        """Read the listings of the fixtures that the answers are about. Returns the field names that they have."""
        paths = collections.defaultdict(set)
        for slug, f in self.fixtures.items():
            cases = (f.entries.keys() & answers.keys()) | {c for c, a in answers.items() if any(r["fixture"] == slug for r in a.get("rows") or [])}
            for c in cases:
                a = answers[c]
                found = [x for r in a.get("rows") or [] if r["key"] in ("right", "lenient") for x in (parsed(r["value"]) if isinstance(parsed(r["value"]), list) else [])]
                paths[slug] |= {x["path"] for x in [*found, *(a.get("not_compared") or [])] if isinstance(x, dict) and isinstance(x.get("path"), str)}
        fields = set()
        for slug, wanted in paths.items():
            self.fixtures[slug].load(wanted)
            fields |= {k for lines in self.fixtures[slug].shown.values() for line in lines for k in line}
        for f in self.fixtures.values():   # the answers may all be about volumes that Linux refuses
            if "type" in fields:
                break
            fields |= {k for lines in f.look_up({"/"}).values() for line in lines for k in line}
        self.touched = [self.fixtures[s] for s in sorted(paths)]
        return fields - {"path"}

    def blocks(self, rows, fixtures):
        """{fixture: block} as expect.py derives them with this table."""
        with tempfile.TemporaryDirectory(prefix="corpus-answers-") as tmp:
            hand = Path(tmp) / "expect.tsv"
            hand.write_text(table_text("", rows), encoding="utf-8", newline="\n")
            catalog = expect.open_catalog(self.catalog, hand)
        out = {}
        for f in fixtures:
            design = self.catalog / "designs" / f"{f.slug}.json"
            out[f.slug] = expect.derive(f.slug, f.build, f.view, {"cases": f.tally}, catalog, fl.load_json(design) if design.is_file() else None,
                                        expect.text_of(f.path.parent / f"{f.slug}.readme.md"), f.manifest.get("images") or ())[0]
        return out

    def with_rows(self, rows):
        """The table with these new rows."""
        return merged(self.old, rows)

    def problems(self, fixture, block):
        out = [f"{code}: {text}" for code, text in expect.problems(block, fl.aimed_cases(fixture.build), fixture.view)]
        manifest = {**fixture.manifest, "expect": block}
        return out + [f"schema: {x}" for x in self.schemas.errors(manifest, fl.SCHEMA_BASE + fl.SCHEMA_FILES["manifest"]) if x.startswith("$.expect")]


def contained(work, rows, report):
    """Report the disks that only contain a case and show there what was corrected on a disk made for it: a person decides."""
    wanted, found = collections.defaultdict(set), collections.defaultdict(list)
    for slug, case, key, value, _ in rows:
        for made in [f for f in work.touched if key == "right" and case in f.entries and slug in ("*", f.slug)]:
            for x in json.loads(value):
                old = made.shown.get(x["path"])
                if old and made.view.opens and "line" not in x:
                    at = (made.tally.get(case) or {}).get("at")
                    wanted[case].add((x["path"], x.get("field"), dumped(old[0].get(x["field"])) if "field" in x else None, isinstance(at, str) and at.split("#")[0] == x["path"]))
    said = {(r[0], r[1]) for r in rows if r[2] == "right"}
    for f in work.fixtures.values() if wanted else ():
        here = {}
        for c in wanted.keys() & f.tally.keys() - f.entries.keys():
            at = (f.tally[c] or {}).get("at")
            if (f.slug, c) not in said:
                here[c] = [(at.split("#")[0] if is_at and isinstance(at, str) else path, field, old) for path, field, old, is_at in wanted[c]]
        shown = f.look_up({p for xs in here.values() for p, _, _ in xs}) if here else {}
        for c, xs in here.items():
            for path, field, old in xs:
                lines = shown.get(path, [])[:1]
                if any(field is None or old == dumped(x.get(field)) for x in lines):
                    found[c, field or "is there", old].append(f"{f.slug} {path}")
    report.lost["Disks that contain a case and show what is corrected on the disk made for it"] = [
        f"{c}: {field}{'' if old is None else ' ' + old[:60]}: {', '.join(xs[:3])}{f' and {len(xs) - 3} more' if len(xs) > 3 else ''}" for (c, field, old), xs in sorted(found.items(), key=str)]


def settle(work, answers, report):
    """(the new rows, the blocks) that hold together."""
    fields = work.load(answers)
    by_case = {}
    for case, a in sorted(answers.items()):
        if a["outcome"] == "open":
            continue
        try:
            why = expect.one_line(a.get("decided_by") or "")
            by_case[case] = [(slug, case, key, value, why) for slug, key, value in Answer(case, a, work.fixtures, fields, work.skip, report).rows()]
        except Refused as e:
            report.refused[case] = e.args
    before = work.blocks(work.old, work.touched)
    known = {f.slug: set(work.problems(f, before[f.slug])) for f in work.touched}
    todo, blocks = work.touched, {}
    while todo:
        rows = work.with_rows([r for rs in by_case.values() for r in rs])
        blocks.update(work.blocks(rows, todo))
        bad = {}
        for f in todo:
            block = blocks[f.slug]
            for p in work.problems(f, block):
                if p in known[f.slug]:
                    continue
                index = re.match(r"schema: \$\.expect\.(cases|right|not_compared)\[?\.?(\d+)", p)
                item = block[index[1]][int(index[2])] if index else {}
                item = item if isinstance(item, dict) else {}
                named = [item.get("id") or item.get("case")] if index else re.findall(r"[A-Z0-9]+(?:-[A-Z0-9]+)+", p.split(": ")[1])
                mine = [c for c, rs in by_case.items() if any(r[0] == f.slug or r[0] == "*" and c in f.entries for r in rs)]
                for c in [c for c in named if c in by_case] or mine:
                    bad.setdefault(c, f"{f.slug}: {p}")
        for c, p in bad.items():
            report.refused[c] = ("the block would be inconsistent, " + p.split(": ")[1], p)
            by_case.pop(c)
        todo = [f for f in work.touched if bad.keys() & (f.entries.keys() | f.tally.keys()) or any(r["fixture"] == f.slug for c in bad for r in answers[c].get("rows") or [])]
    for f in work.touched:
        now = {e["id"]: e for e in blocks[f.slug]["cases"]}
        lost = [e["id"] for e in before[f.slug]["cases"] if e.get("proven") and not now[e["id"]].get("proven")]
        report.count["entries no longer proven: the wrong reader has to be compared again"] += len(lost)
    contained(work, [r for rs in by_case.values() for r in rs], report)
    return [r for rs in by_case.values() for r in rs], blocks


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("format")
    ap.add_argument("answers", nargs="+", type=Path)
    ap.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[3])
    ap.add_argument("--store", nargs="+", type=Path, default=[])
    ap.add_argument("--report", type=Path)
    ap.add_argument("--write", action="store_true")
    a = ap.parse_args()
    report = Report()
    answers, work = read_answers(a.answers, a.format, report), Work(a.format, a.root, a.store)
    rows, blocks = settle(work, answers, report)
    table = work.with_rows(rows)
    report.count["older rows replaced"] = len(work.old) + len(rows) - len(table)
    changed = [f for f in work.touched if f.manifest.get("expect") != blocks[f.slug]]
    report.count["blocks changed"] = len(changed)
    if a.write:
        fl.atomic_write_text(work.table, table_text(work.text, table))
        for f in changed:
            fl.atomic_write_text(f.path, expect.dumped({**f.manifest, "expect": blocks[f.slug]}))
        catalog = expect.open_catalog(work.catalog)
        for f in work.touched:
            if expect.of_fixture(f.path, catalog, a.store)[0] != fl.load_json(f.path):
                raise fl.Fatal(f"{f.slug}: the written block is not what expect.py derives")
    text = report.text(answers, rows, f"# {a.format}: " + ("written" if a.write else "dry run"))
    if a.report:
        a.report.parent.mkdir(parents=True, exist_ok=True)
        fl.atomic_write_text(a.report, text)
    sys.stdout.reconfigure(encoding="utf-8", errors="backslashreplace")
    print(text if not a.report else "\n".join(text.split("\n## ")[0].split("\n")[2:]))
    return 1 if report.refused else 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except fl.Fatal as e:
        print(f"apply-answers: {e}", file=sys.stderr)
        sys.exit(2)
