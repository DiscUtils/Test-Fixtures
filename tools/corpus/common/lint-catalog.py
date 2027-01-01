#!/usr/bin/env python3
"""Lint of the catalog files: shape, words, links, and the limits of the rule book that a script can count (case-rules.md, record-format.md).

Usage:
    python tools/corpus/common/lint-catalog.py catalog/<fs> [--done] [--images images/<fs>]         every file of the catalog that it knows
    python tools/corpus/common/lint-catalog.py catalog/<fs>/cases.jsonl [--done] [--images images/<fs>] [--near [SHARE]]
    python tools/corpus/common/lint-catalog.py catalog/<fs>/{writer-recipes,ledger}.jsonl catalog/<fs>/{variation,map,areas,names,readers}.tsv
    python tools/corpus/common/lint-catalog.py catalog/<fs>/sources.json catalog/<fs>/{README,rules,causes}.md
    python tools/corpus/common/lint-catalog.py <unit>/out.jsonl --kind cases --catalog catalog/<fs>
    options: --catalog DIR (where the sibling files are, default: the file's folder), --kind K (when the file name is not standard),
             --anchors DIR (the on-disk lists, default <repo>/.corpus-work/<fs>/lists/on-disk for the catalog DIR = <repo>/catalog/<fs>)

Python 3.8 or later, standard library. Exits 1 when anything is reported, 2 on unreadable input. Each problem goes as
`file:line ID: where: message [rule]` to the report file (--report FILE, default .corpus-work/<fs>/lint-report.txt), or to stdout with
--verbose; the default output is one line on stderr: the count per rule and the report path.

cases.jsonl, record by record: the fields, the words, the required fields of each class [field-missing], fields of another class
[field-class], class and area as in the name [id], a mistake that names none ("nothing differs", "needs none of them") [no-mistake], links [link-*], routes and edits, checksums [checksum], settings, keys.tsv
[option-key], locators.tsv [locator], causes.md [cause], areas.tsv [area]. A guard leaves no checksum wrong; damage has `recompute` only
for cause e or when `not_written` says why the checksum is right.
cases.jsonl, over the whole set: a number once per area, whatever the class, and none that candidates.tsv has as that of an earlier case
[number]; no two cases with the same sentence, case and punctuation aside [same-mistake]; one guard per structure, kind and bound, one
`seen` per structure, one `escape` per format, one `magic`, `unknown` or `checksum` per `of` (a `magic` without `of`: one per format) [limit]. A unit's file is counted
together with the catalog's.
cases.jsonl of a catalog only: what readers.tsv must have [readers] (a valid case an outside reader with the expected result, and two when no writer makes the form, or one
working system where `basis` is written or defined; a broken one two outside programs, one of them a reader, or the driver that defines the format with the expected result), and with --images what the manifests must have [image] [split] [slug].
One answer in three places (NOTE-12c 1): the record's expected.result and expected.basis against each manifest's entry of the case (with
--images) and against each row of expect.tsv with the key `result` or `basis` for the case (any fixture, `*` too; a value `-` takes the key
away and is no answer) [result-differs] [basis-differs]. A manifest's entry without a basis is not compared for it.
gaps.tsv is read with the cases, a unit's own one beside its file too: a required field that is missing, or `image`, `split` or
`readers`, is no problem when a row names it (`expected` stands for all of its fields, `image` for the readers too), and a row that
nothing needs is one [gap-stale].
The anchor lists are work files; checks that need them run only when they exist. No claim is judged here.
A link to a case that a `wanted` candidate already names is good until --done.
--done     the end of a run: gaps.tsv is empty, no `open` entry and no `ref:` placeholder is left, writers and structs are complete.
--near     lists pairs of cases whose sentences share at least SHARE (default 0.6) of their words, rare words weighing more; no problem.
"""
import argparse
import json
import math
import os
import re
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import casebook  # noqa: E402
import gitrel  # noqa: E402

RECORD_FORMAT = 6  # the version of .claude/skills/_shared/record-format.md this lint checks; rules.md must name it
READER = ("reads-as-valid", "warn-continue", "refuses", "read-only-only", "error-on-access", "goes-read-only", "uses-redundant-copy",
          "hangs", "crashes", "not-detected")
CHECKER = ("no-change", "fix-no-loss", "fix-discards-data", "report-only", "abort", "not-detected")
# formats whose original program is the only reader there is (NOTE-11h 1, lvm2 on Linux): a broken case needs that working system with the
# expected result instead of two outside readers. LINT_ONE_READER (comma list) replaces it, for the tests.
ONE_READER = set(filter(None, os.environ.get("LINT_ONE_READER", "lvm").split(",")))
# formats that one Linux driver defines (case-rules B, which program is the original): a broken case that it answers as recorded needs no second reader
LINUX_DEFINES = ("ext4", "xfs", "btrfs", "squashfs")
READS = ("reads-as-valid", "warn-continue", "read-only-only", "goes-read-only", "uses-redundant-copy")   # a reader's words that give the answer reads-as-valid
ORIGINS = ("system", "tool", "ours", "under-test")
READER_ROLES = ("reader", "checker")
BUILD_BY = ("writer", "field-edit")
ROLES = ("reference-writer", "common-writer", "reference-reader", "foreign-creator")
FILE_ROLES = ("image", "descriptor", "extent", "parent", "log", "journal")
CHECKSUM = ("recompute", "leave-stale", "none")
OPTION_KEY = re.compile(r"^[^:\s]+:\S+")
ENV_KEY = re.compile(r"^[^:\s]+:[A-Z][A-Z0-9_]*$")   # '<tool>:NAME': an environment variable spelled as an option key
CASE_ID_REF = re.compile(r"\b[A-Z][A-Z0-9]*(?:-[A-Z0-9]+)*-\d{3,}\b|\(this case\)")  # a value that names a case: a `see` variant
OLD_NAME = re.compile(r"^[A-Z][A-Z0-9]*(?:-[A-Z0-9]+)*-\d{3,}(?:#\d+)?$")
AREA_WORD = re.compile(r"^[A-Z][A-Z0-9]*$")
CHECKSUM_WORD = re.compile(r"checksum|csum|crc", re.IGNORECASE)
DIMENSIONS = ("length-count", "encoding-case", "representation", "nesting-depth", "ordering", "holes-sparse", "version-feature",
              "redundancy", "damage-interrupted")
VAR_KINDS = ("case", "candidate", "n/a")
RECORDED_AS = ("none", "latest-tools-option", "latest-driver", "older-driver")
SOURCE_KINDS = ("git", "archive", "document", "observed")
AUTHORITY_CLASS = ("reference-implementation", "specification", "reverse-engineered")
OPEN_KINDS = ("user", "dispute")

CASE_FIELDS = {"id", "class", "area", "scenario", "mistake", "build", "expected", "cause", "guard", "check", "pointers", "old", "requires",
               "excludes", "variants", "files", "device", "reader_parameters", "lookup", "anchors", "open", "notes"}
CLASS_FIELD = {"DMG": "cause", "GRD": "guard", "CHK": "check"}
PART_KEYS = {"cause": {"kind", "key", "written", "not_written", "reference"}, "guard": {"structure", "kind", "bound", "reader"},
             "check": {"kind", "of"}, "expected": {"result", "basis", "shows", "fails", "still_reads", "lenient_answer", "limit"}}
REQUIRED = ("id", "class", "area", "scenario", "mistake", "build", "expected.result", "expected.basis", "pointers")
RECIPE_FIELDS = {"id", "what", "writer", "options", "pointers", "forms", "notes"}
LEDGER_FIELDS = ("id", "change_key", "cases", "recorded_as", "driver_needed", "migration", "pointers", "notes")
EDIT_KEYS = {"structure", "field", "offset", "size", "value"}
BUILD_KEYS = {"writer": {"by", "writer", "options", "era", "how", "requires", "excludes"},
              "field-edit": {"by", "base", "edits", "how", "checksum", "requires", "excludes"}}

HEDGES = re.compile(r"\b(may|maybe|might|possibly|likely|unlikely|probably|presumably|perhaps|seems?|appears? to|unclear|uncertain|"
                    r"unsure|not sure|tbd|todo|to be determined|could be|unverified)\b", re.IGNORECASE)
NO_MISTAKE = re.compile(r"\b(nothing (?:can |could |would |will )?differs?|nothing (?:is |would be )?different|need(?:s)? none of them|no wrong (?:result|answer)|"
                        r"no (?:visible |visibly )?differen(?:ce|t result)|reads? (?:the image|the volume|everything|all of it) the same|no (?:reader )?mistake (?:is )?(?:possible|to make)|"
                        r"cannot go wrong|no effect on (?:the )?(?:listing|result))\b", re.IGNORECASE)
QUOTED = re.compile(r"\"[^\"]*\"|'[^']*'|`[^`]*`|“[^”]*”|‘[^’]*’")
LED_ID = re.compile(r"^([A-Z][A-Z0-9]*)-V-(\d{3,})$")
REC_ID = re.compile(r"^([A-Z][A-Z0-9]*)-R-(\d{3,})$")
KINDS = {"cases": "case", "recipes": "recipe", "ledger": "ledger"}
FILES = {"cases.jsonl": "cases", "writer-recipes.jsonl": "recipes", "ledger.jsonl": "ledger", "variation.tsv": "variation", "map.tsv": "map",
         "areas.tsv": "areas", "names.tsv": "names", "readers.tsv": "readers", "causes.md": "causes", "sources.json": "sources",
         "README.md": "readme", "rules.md": "rules"}
TSV_COLUMNS = {"variation": casebook.VARIATION_COLUMNS, "map": casebook.MAP_COLUMNS,
               "areas": casebook.AREA_COLUMNS, "names": casebook.NAME_COLUMNS, "readers": casebook.READER_COLUMNS}
WRITER_KEYS = ("writer", "option", "role", "era", "pointer")
WRITER_OPTIONAL = ("via", "paths", "until")  # via: how the writer reaches the format (prose); paths: the writer's source paths; until: the last release that has it (a predecessor driver)
README_SECTIONS = ("Format", "Current as of", "State", "Known gaps", "For the next phase", "Features", "See also")


def id_kind(value):
    if casebook.parse(value):
        return "case"
    return "ledger" if LED_ID.match(value) else "recipe" if REC_ID.match(value) else None


def is_str(v):
    return isinstance(v, str) and v.strip() != ""


def is_int(v):
    return isinstance(v, int) and not isinstance(v, bool)


def is_empty(v):
    return v is None or v == [] or v == {} or isinstance(v, str) and not v.strip()


def as_list(v):
    return [] if v is None else v if isinstance(v, list) else [v]


def folded(text):
    """the text as two sentences are compared: small letters, no punctuation, single spaces"""
    return " ".join(re.findall(r"\w+", str(text).casefold()))


class Report:
    def __init__(self):
        self.items = []

    def add(self, file, line, rid, rule, where, msg):
        self.items.append((file, line, rid, rule, where, msg))

    def lines(self):
        return [f"{file}:{line} {rid}: {where + ': ' if where else ''}{msg} [{rule}]" for file, line, rid, rule, where, msg in self.items]


def read_text(path):
    return Path(path).read_text(encoding="utf-8-sig")


def read_jsonl(path, report=None):
    """[(line number, record)]; a line that is not a JSON object is reported, not fatal."""
    out = []
    for number, raw in enumerate(read_text(path).split("\n"), 1):
        if not raw.strip():
            continue
        try:
            record = json.loads(raw)
        except json.JSONDecodeError as error:
            if report:
                report.add(path.name, number, "-", "json", "", f"not JSON ({error})")
            continue
        if isinstance(record, dict):
            out.append((number, record))
        elif report:
            report.add(path.name, number, "-", "json", "", f"not a JSON object (got {type(record).__name__}): {raw.strip()[:60]}")
    return out


def read_tsv(path):
    lines = [l.rstrip("\r") for l in read_text(path).split("\n")]
    rows = [(n, l.split("\t")) for n, l in enumerate(lines, 1) if l.strip()]
    return rows[0][1] if rows else [], rows[1:]


def read_causes(path):
    """[(line, key, kind, source)] of the table in causes.md: the rows with the key in backticks in the first column, below a header with
    a column Kind; None when the file has no such table."""
    head, out, seen = None, [], False
    for n, line in enumerate(read_text(path).split("\n"), 1):
        if not line.lstrip().startswith("|"):
            head = None
            continue
        cells = [c.strip() for c in re.split(r"(?<!\\)\|", line.strip().strip("|"))]
        if head is None:
            head = [c.lower() for c in cells]
            seen = seen or "kind" in head
            continue
        key = re.match(r"^`([^`]+)`$", cells[0])
        if key and "kind" in head:
            row = dict(zip(head, cells))
            out.append((n, key[1], row.get("kind", ""), row.get("source", "")))
    return out if seen else None


class Ctx:
    """The catalog files beside the one being linted: the ID index for links, the tables, the writer names, the anchors."""

    def __init__(self, folder, own_kind, own_path, done, anchors):
        self.folder, self.done, self.anchors_dir = Path(folder), done, Path(anchors)
        self.whole = Path(own_path).resolve().parent == self.folder.resolve()   # the catalog's own file, not a unit's
        self.recs = {k: {} for k in KINDS.values()}
        self.present = {}
        for name, key in FILES.items():
            if key in KINDS:
                # the file being linted first, then the catalog's own file of that kind: a unit's file links to records it does not carry
                paths = [self.folder / name]
                if key == own_kind:
                    paths = [Path(own_path)] + ([] if Path(own_path).resolve() == paths[0].resolve() else paths)
                self.present[key] = any(p.is_file() for p in paths)
                for path in paths:
                    if path.is_file():
                        for _, rec in read_jsonl(path):
                            if isinstance(rec.get("id"), str):
                                self.recs[KINDS[key]].setdefault(rec["id"], rec)
        sources = Path(own_path) if own_kind == "sources" else self.folder / "sources.json"
        self.writers = None
        try:
            data = json.loads(read_text(sources)) if sources.is_file() else None
        except json.JSONDecodeError:
            data = None
        writers = data.get("writers") if isinstance(data, dict) else None
        if isinstance(writers, list):
            self.writers = {w["writer"] for w in writers if isinstance(w, dict) and is_str(w.get("writer"))}
        # committed key list, locators, areas and causes: checked against only when the file exists
        self.keys = self.locators = None
        if (self.folder / "keys.tsv").is_file():
            self.keys = {r["key"] for r in casebook.table(self.folder / "keys.tsv") if r.get("key")}
        if (self.folder / "locators.tsv").is_file():
            self.locators = {r["structure"]: int(r["size"]) if r.get("size", "").isdigit() else None
                             for r in casebook.table(self.folder / "locators.tsv") if r.get("structure")}
        self.areas = {r["area"] for r in casebook.table(self.folder / "areas.tsv", casebook.AREA_COLUMNS)} \
            if own_kind != "areas" and (self.folder / "areas.tsv").is_file() else None
        self.causes = {key: kind for _, key, kind, _ in read_causes(self.folder / "causes.md") or []} \
            if (self.folder / "causes.md").is_file() else None
        self.candidates = {r["key"]: r for r in casebook.candidates(self.folder)}
        self.wanted = {r["into"] for r in self.candidates.values() if r["state"] == "wanted"}   # named cases whose record is still to be written
        self.rules = read_text(self.folder / "rules.md") if (self.folder / "rules.md").is_file() else ""
        self.gaps = []   # [file name, line, id, field, note, judged], judged: a row that nothing needs is a problem here
        if own_kind == "cases":
            own = Path(own_path).resolve().parent / "gaps.tsv"
            for path, judged in [(own, True)] + ([] if self.whole else [(self.folder / "gaps.tsv", False)]):
                if path.is_file():
                    head, rows = read_tsv(path)
                    if tuple(head) != casebook.GAP_COLUMNS:
                        raise ValueError(f"{path}: columns are {' '.join(head)}, not {' '.join(casebook.GAP_COLUMNS)}")
                    self.gaps += [(path.name, n, *(c.strip() for c in (cells + ["", ""])[:3]), judged) for n, cells in rows]
        self.gap_fields = {}
        for _, _, rid, field, _, _ in self.gaps:
            self.gap_fields.setdefault(rid, set()).add(field)
        self.needed = {}   # {id: fields that are missing, whether a row names them or not}
        self.target = None

    def lookup(self, value):
        kind = id_kind(value)
        return kind, (self.recs[kind].get(value) if kind else None)

    def gap(self, rid, field):
        """Notes that the field is missing; whether a row of gaps.tsv names it, or a field that holds it."""
        self.needed.setdefault(rid, set()).add(field)
        parts = field.split(".")
        return any(".".join(parts[:i]) in self.gap_fields.get(rid, ()) for i in range(1, len(parts) + 1))


def hedge_free(text):
    hit = HEDGES.search(QUOTED.sub("", text))
    return hit.group(0) if hit else None


class Rec:
    """Problem reporter for one record."""

    def __init__(self, report, file, line, rid, ctx):
        self.report, self.file, self.line, self.rid, self.ctx = report, file, line, rid, ctx

    def err(self, rule, where, msg):
        self.report.add(self.file, self.line, self.rid, rule, where, msg)

    def missing(self, field, msg, where=None):
        """a required field that is not there: a problem unless gaps.tsv says so"""
        if not self.ctx.gap(self.rid, field):
            self.err("field-missing", where or field, msg + " (or a row in gaps.tsv)")

    def link(self, where, value, kinds):
        """Check one ID link: well formed, same format, resolves, expected kind."""
        if not is_str(value):
            return self.err("link-id", where, f"must be an ID string, got {json.dumps(value)[:40]}")
        if value.startswith("ref:"):
            if self.ctx.done:
                self.err("placeholder", where, f"open cross-area placeholder {value!r}")
            return
        kind, target = self.ctx.lookup(value)
        if kind is None:
            return self.err("link-id", where, f"{value!r} is not a record ID")
        if self.ctx.target and value.split("-")[0] != self.ctx.target:
            return self.err("link-format", where, f"{value} belongs to another format (this catalog is {self.ctx.target})")
        if kind not in kinds:
            return self.err("link-kind", where, f"{value} is a {kind} ID, expected {' or '.join(kinds)}")
        if target is None and (self.ctx.done or value not in self.ctx.wanted):
            present = next(k for k, v in KINDS.items() if v == kind)
            note = "" if self.ctx.present.get(present) else f" (no {next(f for f, k in FILES.items() if k == present)} beside this file)"
            self.err("link-missing", where, f"{value} does not exist{note}")

    def links(self, where, value, kinds):
        if not isinstance(value, list):
            return self.err("field-type", where, "must be a list of IDs")
        seen = set()
        for i, item in enumerate(value):
            self.link(f"{where}[{i}]", item, kinds)
            if is_str(item) and item in seen:
                self.err("link-dup", f"{where}[{i}]", f"{item} listed twice")
            seen.add(str(item))

    def candidate(self, where, key):
        """Check one candidate key: a row of candidates.tsv that is not the same as something else."""
        row = self.ctx.candidates.get(key)
        if row is None:
            self.err("link-missing", where, f"{key!r} is no case name and no key of candidates.tsv")
        elif row["into"]:
            self.err("link-removed", where, f"{key!r} stands for {row['into']}: name that")

    def strings(self, where, value):
        if not isinstance(value, list) or not all(is_str(v) for v in value):
            self.err("field-type", where, "must be a list of non-empty strings")

    def vocab(self, where, value, allowed):
        if value not in allowed:
            self.err("vocab", where, f"{json.dumps(value)[:50]} is not one of {', '.join(allowed)}")

    def open_field(self, rec):
        if "open" not in rec:
            return
        entries = rec["open"]
        if not isinstance(entries, list):
            return self.err("open", "open", "must be a list of {question, kind, unit}")
        for i, entry in enumerate(entries):
            if not (isinstance(entry, dict) and set(entry) == {"question", "kind", "unit"} and is_str(entry.get("question"))
                    and entry.get("kind") in OPEN_KINDS and is_str(entry.get("unit"))):
                self.err("open", f"open[{i}]", f"needs question, kind ({' or '.join(OPEN_KINDS)}) and unit: {json.dumps(entry)[:80]}")
        if self.ctx.done and entries:
            self.err("open-entry", "open", f"{len(entries)} unresolved: {str(entries[0].get('question') if isinstance(entries[0], dict) else entries[0])[:70]}")

    def edits(self, where, edits):
        if not isinstance(edits, list) or not edits:
            return self.err("field-edit", where, "must be a non-empty list of {structure, field, offset, size, value}")
        for i, edit in enumerate(edits):
            w = f"{where}[{i}]"
            if not isinstance(edit, dict):
                self.err("field-edit", w, "must be an object")
                continue
            for key in ("structure", "field"):
                if not is_str(edit.get(key)):
                    self.err("field-edit", f"{w}.{key}", "missing or not a string")
            for key in ("offset", "size"):
                value = edit.get(key)
                if not is_int(value):
                    self.err("field-edit-int", f"{w}.{key}", f"must be an integer, got {json.dumps(value)[:30]}")
                elif value < 0 or (key == "size" and value < 1):
                    self.err("field-edit-int", f"{w}.{key}", f"{value} is out of range")
            if edit.get("value") is None or isinstance(edit.get("value"), (bool, list, dict)):
                self.err("field-edit", f"{w}.value", "missing, or not a string or number")
            for key in sorted(set(edit) - EDIT_KEYS):
                self.err("field-unknown", f"{w}.{key}", "not a field-edit key")
            if self.ctx.locators is not None and is_str(edit.get("structure")):
                names = [n for n in self.ctx.locators if edit["structure"] == n or edit["structure"].startswith(n + " ")]
                if not names:
                    self.err("locator", f"{w}.structure", f"{edit['structure'][:50]!r} starts with no structure of locators.tsv")
                else:
                    size = self.ctx.locators[max(names, key=len)]
                    if size is not None and is_int(edit.get("offset")) and is_int(edit.get("size")) and edit["offset"] + edit["size"] > size:
                        self.err("locator", w, f"offset {edit['offset']} + size {edit['size']} is past the structure's {size} bytes")

    def build_options(self, where, recipe):
        """A latest-era route's options are options of its writer, when keys.tsv lists any option of that writer (a writer
        keys.tsv does not name, or names under another tool name, is not checked). Checked: in a string element whose first
        word starts with '-', every word that starts with '-' and is not a number ('--opt=value' by its name); in an object
        element, an "option" value or a key that starts with '-'. A tool whose single-dash keys are all one letter parses with
        getopt: there a word passes when its first letter is a key (bundled flags '-fy', attached values '-j4')."""
        keys, wr, opts = self.ctx.keys, recipe.get("writer"), recipe.get("options")
        if keys is None or not is_str(wr) or not isinstance(opts, list):
            return
        own = [k[len(wr) + 1:] for k in keys if k.startswith(wr + ":-")]
        if not own:
            return
        getopt = all(len(k) == 2 for k in own if not k.startswith("--"))

        def known(word):
            word = word.split("=", 1)[0] if word.startswith("--") else word
            if f"{wr}:{word}" in keys:
                return True
            return getopt and not word.startswith("--") and len(word) > 2 and f"{wr}:{word[:2]}" in keys

        for i, o in enumerate(opts):
            words = []
            if is_str(o) and o.split() and o.split()[0].startswith("-"):
                words = o.split()
            elif isinstance(o, dict):
                if is_str(o.get("option")):
                    opt = o["option"]
                    words = [opt.split(":", 1)[1]] if opt.startswith(wr + ":") else [opt] if opt.startswith("-") else []
                else:
                    words = [k for k in o if is_str(k) and k.startswith("-")]
            for word in words:
                if word.startswith("-") and len(word) > 1 and not re.fullmatch(r"-\d+(\.\d+)?", word) and not known(word):
                    self.err("option-key", f"{where}.options[{i}]", f"{wr}:{word.split('=', 1)[0]} is not a key of keys.tsv: "
                             f"{wr} has no such option (or the element holds another tool's options)")

    def recipe(self, where, recipe, own_id):
        """one build route"""
        if not isinstance(recipe, dict):
            return self.err("build", where, "must be an object")
        by = recipe.get("by")
        if by not in BUILD_BY:
            return self.err("vocab", f"{where}.by", f"{json.dumps(by)} is not one of {', '.join(BUILD_BY)}")
        for key in sorted(set(recipe) - BUILD_KEYS[by]):
            self.err("field-unknown", f"{where}.{key}", f"not a {by} build key")
        for key in ("how", "writer", "era") if by == "writer" else ("how", "base", "edits", "checksum"):
            if is_empty(recipe.get(key)):
                self.missing(f"build.{key}", f"required on a {by} route", f"{where}.{key}")
        if "how" in recipe and not isinstance(recipe["how"], str):
            self.err("field-type", f"{where}.how", "must be a string: the steps in prose")
        if by == "writer":
            if not is_empty(recipe.get("writer")):
                self.writer_name(f"{where}.writer", recipe["writer"])
            if "options" not in recipe:
                self.missing("build.options", "required on a writer route (an empty list when none)", f"{where}.options")
            elif not isinstance(recipe["options"], list):
                self.err("build", f"{where}.options", "must be a list (empty when none)")
            era = recipe.get("era")
            if era == "latest":
                self.build_options(where, recipe)
            if era == "latest" or is_empty(era):
                return
            if not (is_str(era) and era.startswith("older:")):
                return self.err("build", f"{where}.era", f"must be 'latest' or 'older:<writer> <release or era>', got {json.dumps(era)[:40]}")
            rest, known = era[len("older:"):], self.ctx.writers
            if known is not None:
                match = [w for w in known if rest.startswith(w + " ") and rest[len(w):].strip()]
                if not match:
                    self.err("writer", f"{where}.era", f"'{rest}' does not start with a writer of sources.json followed by a release or era")
            elif self.ctx.done:
                self.err("writer", f"{where}.era", "no writers in a sources.json beside this file")
        else:
            base = recipe.get("base")
            if not is_empty(base) and base != "fresh image":
                self.link(f"{where}.base", base, ("case",))
                if base == own_id:
                    self.err("link-self", f"{where}.base", "names the case itself")
            if not is_empty(recipe.get("edits")):
                self.edits(f"{where}.edits", recipe["edits"])
            if not is_empty(recipe.get("checksum")) and recipe["checksum"] not in CHECKSUM:
                self.err("checksum", f"{where}.checksum", f"{json.dumps(recipe['checksum'])[:50]} is not one of {', '.join(CHECKSUM)} (the reason goes in how)")

    def writer_name(self, where, name):
        if not is_str(name):
            return self.err("build", where, "missing or not a string")
        if self.ctx.writers is not None:
            if name not in self.ctx.writers:
                self.err("writer", where, f"{name!r} is not a writer of sources.json")
        elif self.ctx.done:
            self.err("writer", where, "no writers in a sources.json beside this file")


def requires_lists(r, holder, own_id, prefix=""):
    """`requires` and `excludes` of a case, or of one of its build routes (which then replace the case's for that route)."""
    for key in ("requires", "excludes"):
        if key not in holder:
            continue
        if not isinstance(holder[key], list):
            r.err("requires", prefix + key, "must be a list")
            continue
        for i, entry in enumerate(holder[key]):
            w = f"{prefix}{key}[{i}]"
            if not isinstance(entry, dict):
                r.err("requires", w, "must be an object")
            elif set(entry) == {"option", "value"}:
                opt = entry["option"]
                if not (is_str(opt) and re.match(r"^[^:\s]+:\S+", opt)):
                    r.err("requires", w, f"option must be '<tool>:<option>', got {json.dumps(opt)[:40]}")
                if not isinstance(entry["value"], str):
                    r.err("requires", w, "value must be a string")
                elif "," in entry["value"]:
                    r.err("requires-token", w, "a comma list is one entry per token (record-format section 5)")
                if is_str(opt) and r.ctx.keys is not None and opt not in r.ctx.keys:
                    r.err("option-key", w, f"{opt} is not a key of keys.tsv (record-format section 5)")
                if is_str(opt) and ENV_KEY.match(opt):
                    r.err("requires-token", w, "an environment variable is '<tool>:env' with the value NAME=value (record-format section 5)")
            elif set(entry) == {"mount"}:
                if not is_str(entry["mount"]):
                    r.err("requires", w, "mount must be a string")
                elif entry["mount"] == "rw":
                    r.err("requires-token", w, "a plain read-write mount is not a setting the packer keeps apart (record-format section 5)")
                elif "," in entry["mount"]:
                    r.err("requires-token", w, "a comma list is one entry per token (record-format section 5)")
            elif set(entry) == {"case"}:
                r.link(f"{w}.case", entry["case"], ("case",))
                if entry["case"] == own_id:
                    r.err("link-self", w, "requires the case itself")
            else:
                r.err("requires", w, f"not machine-readable: {json.dumps(entry)[:80]}")


def routes(rec):
    """the build routes of a case, the default first"""
    return [b for b in as_list(rec.get("build")) if isinstance(b, dict)]


def token_name(value):
    """the name a requires value or variant value is matched on: without a leading ^, the part before = (record-format section 5)"""
    return str(value).lstrip("^").split("=", 1)[0]


def varied_pinned(r, rec):
    """record-format section 5: `requires` never lists a setting that `variants` varies. When all of a variant's values share
    one name (x and ^x, hash_alg=legacy and hash_alg=tea), only a requires value with that name pins it; otherwise any entry with
    the variant's key does."""
    lists = [("", rec)] + [(f"build[{i}]." if isinstance(rec.get("build"), list) else "build.", b) for i, b in enumerate(routes(rec))]
    for v in rec.get("variants") or []:
        if not (isinstance(v, dict) and is_str(v.get("setting")) and isinstance(v.get("values"), list)):
            continue
        names = {token_name(x) for x in v["values"]}
        for prefix, holder in lists:
            for i, entry in enumerate(holder.get("requires") or [] if isinstance(holder.get("requires"), list) else []):
                if not isinstance(entry, dict):
                    continue
                key = entry.get("option") if "option" in entry else "mount" if "mount" in entry else None
                value = entry.get("value", entry.get("mount"))
                # a mount option is matched by its name before =, whatever the other values of the variant are
                if key == v["setting"] and (len(names) != 1 and key != "mount" or token_name(value) in names):
                    r.err("varied-pinned", f"{prefix}requires[{i}]", f"pins {key} {value!r}, which variants varies: values that cannot "
                                                                    "give the form go in excludes, the default's value in build.how")


def base_in_requires(r, rec):
    """record-format section 5: the base of a field-edit route replaces a {"case"} entry for it; the case's own lists
    describe the default route"""
    for i, route in enumerate(routes(rec)):
        base = route.get("base") if route.get("by") == "field-edit" else None
        if not is_str(base) or base == "fresh image":
            continue
        holders = [(f"build[{i}]." if isinstance(rec.get("build"), list) else "build.", route)] + ([("", rec)] if i == 0 else [])
        for prefix, holder in holders:
            for j, entry in enumerate(holder.get("requires") if isinstance(holder.get("requires"), list) else []):
                if isinstance(entry, dict) and entry.get("case") == base:
                    r.err("base-in-requires", f"{prefix}requires[{j}]", f"names {base}, the route's field-edit base: the base "
                                                                       "replaces the entry (effective lists come from it)")


def required_fields(rec):
    """the required fields of the record's class, dotted"""
    cls, out = rec.get("class"), list(REQUIRED)
    if cls in CLASS_FIELD:
        out += ["expected.fails", "expected.still_reads"]
    part = rec.get(CLASS_FIELD.get(cls))
    kind = part.get("kind") if isinstance(part, dict) else None
    if cls == "DMG":
        out += ["cause.kind", "cause.key", "cause.written", "cause.not_written"] + (["cause.reference"] if kind == "e" else [])
    elif cls == "GRD":
        out += ["guard.structure", "guard.kind"] + (["guard.bound"] if kind in casebook.BOUNDED else []) + (["guard.reader"] if kind == "seen" else [])
    elif cls == "CHK":
        out += ["check.kind"] + (["check.of"] if kind in ("unknown", "checksum") else []) + (["expected.lenient_answer"] if kind == "checksum" else [])
    return out


def value_of(rec, field):
    for part in field.split("."):
        rec = rec.get(part) if isinstance(rec, dict) else None
    return rec


def class_part(r, rec):
    """cause, guard and check: the field of the class, its words, and what it says about the edits (record-format section 2)"""
    cls, ctx = rec.get("class"), r.ctx
    for owner, field in CLASS_FIELD.items():
        if field in rec and owner != cls:
            r.err("field-class", field, f"only a {owner} case has it")
    field = CLASS_FIELD.get(cls)
    part = rec.get(field)
    if is_empty(part):
        return
    if not isinstance(part, dict):
        return r.err("field-type", field, "must be an object")
    kind = part.get("kind")
    for key in sorted(set(part) - PART_KEYS[field]):
        r.err("field-unknown", f"{field}.{key}", f"not a key of {field}")
    for key, value in part.items():
        if key in PART_KEYS[field] and not isinstance(value, str):
            r.err("field-type", f"{field}.{key}", "must be a string")
    if not is_empty(kind):
        r.vocab(f"{field}.kind", kind, {"cause": casebook.CAUSES, "guard": casebook.GUARD_KINDS, "check": casebook.CHECK_KINDS}[field])
    edits = [(i, b.get("checksum")) for i, b in enumerate(routes(rec)) if b.get("by") == "field-edit"]
    if field == "cause":
        key = part.get("key")
        if is_str(key):
            if ctx.causes is None:
                r.err("cause", "cause.key", "no causes.md beside this file")
            elif key not in ctx.causes:
                r.err("cause", "cause.key", f"{key!r} is no key of causes.md")
            elif kind in casebook.CAUSES and ctx.causes[key] != kind:
                r.err("cause", "cause.kind", f"is {kind}, causes.md has {key} under {ctx.causes[key] or 'no letter'}")
        if "reference" in part and kind in casebook.CAUSES and kind != "e":
            r.err("field-class", "cause.reference", "only cause e has it")
        if kind != "e" and part.get("not_written") and not CHECKSUM_WORD.search(str(part["not_written"])):
            for i, word in edits:
                if word == "recompute":
                    r.err("checksum", f"build[{i}].checksum", "recompute in damage is for cause e, or when not_written says why the checksum is right")
    elif field == "guard":
        if "bound" in part:
            if kind in casebook.BOUNDED:
                if not is_empty(part["bound"]):
                    r.vocab("guard.bound", part["bound"], casebook.BOUNDS)
            elif kind in casebook.GUARD_KINDS:
                r.err("field-class", "guard.bound", f"only for {' and '.join(casebook.BOUNDED)}")
        if "reader" in part and kind in casebook.GUARD_KINDS and kind != "seen":
            r.err("field-class", "guard.reader", "only for seen")
        elif kind == "seen" and is_str(part.get("reader")) and not re.search(r"[\s-]v?\d", part["reader"]):
            r.err("guard", "guard.reader", "names no version")
        if ctx.locators is not None and is_str(part.get("structure")) and folded(part["structure"]) not in {folded(n) for n in ctx.locators} \
                and not ctx.gap(rec["id"], "guard.structure"):
            r.err("locator", "guard.structure", f"{part['structure'][:50]!r} is no structure of locators.tsv")
        for i, word in edits:
            if word == "leave-stale":
                r.err("checksum", f"build[{i}].checksum", "a guard leaves no checksum wrong: recompute or none")


def expected_part(r, rec):
    """`expected` (record-format section 6)"""
    exp = rec.get("expected")
    if is_empty(exp):
        return
    if not isinstance(exp, dict):
        return r.err("field-type", "expected", "must be an object {result, basis, ...}")
    for key in sorted(set(exp) - PART_KEYS["expected"]):
        r.err("field-unknown", f"expected.{key}", "not an expected key")
    for key, words in (("result", casebook.RESULTS), ("basis", casebook.BASES)):
        if not is_empty(exp.get(key)):
            r.vocab(f"expected.{key}", exp[key], words)
    for key in ("shows", "fails", "still_reads", "lenient_answer"):
        if key in exp and not isinstance(exp[key], str):
            r.err("field-type", f"expected.{key}", "must be a string")
    if rec.get("class") == "VAL":
        for key in ("fails", "still_reads"):
            if key in exp:
                r.err("field-class", f"expected.{key}", "only a broken case has it")
    if is_str(exp.get("still_reads")) and folded(exp["still_reads"]) == "nothing":
        r.err("expected", "expected.still_reads", "nothing needs the reason (case-rules 6)")
    if "limit" in exp:
        limit = exp["limit"]
        if not (isinstance(limit, dict) and limit and set(limit) <= {"seconds", "memory_mb"} and all(is_int(v) and v > 0 for v in limit.values())):
            r.err("expected", "expected.limit", "must be {seconds, memory_mb}, one or both, whole numbers above 0")


def lint_case(rec, ctx, r):
    parsed = casebook.parse(str(rec.get("id")))
    if not parsed or parsed[2] == "INV":
        r.err("id", "id", f"{rec.get('id')!r} is not a case name TARGET-CLASS-AREA-NNN")
    else:
        for key, word in (("class", parsed[1]), ("area", parsed[2])):
            if not is_empty(rec.get(key)) and rec[key] != word:
                r.err("id", key, f"{rec[key]!r} is not the {key} of the name, {word}")
        if ctx.areas is not None and parsed[2] not in ctx.areas:
            r.err("area", "area", f"{parsed[2]} is no area of areas.tsv")
    for key in sorted(set(rec) - CASE_FIELDS):
        r.err("field-unknown", key, "not a field of the record (record-format section 1)")
    for field in required_fields(rec):
        if is_empty(value_of(rec, field)):
            r.missing(field, f"required on every {rec.get('class') or ''} case".replace("  ", " "))
    for key in ("area", "scenario", "mistake", "notes"):
        if key in rec and not isinstance(rec[key], str):
            r.err("field-type", key, "must be a string")
        elif key in ("scenario", "mistake") and "\n" in str(rec.get(key)).strip():
            r.err("field-type", key, "must be one line")
    if isinstance(rec.get("mistake"), str) and NO_MISTAKE.search(QUOTED.sub("", rec["mistake"])):
        r.err("no-mistake", "mistake", f"'{NO_MISTAKE.search(QUOTED.sub('', rec['mistake'])).group(0)}' names no mistake: say what a reader shows wrong on this image, or the case goes")
    if isinstance(rec.get("scenario"), str) and hedge_free(rec["scenario"]):
        r.err("hedge", "scenario", f"hedging in scenario ('{hedge_free(rec['scenario'])}'): name the form; uncertainty goes in notes")
    for key in ("pointers", "anchors"):
        if key in rec:
            r.strings(key, rec[key])
    if "old" in rec and not (isinstance(rec["old"], list) and all(is_str(x) and OLD_NAME.match(x) for x in rec["old"])):
        r.err("field-type", "old", "must be a list of names, <ID> or <ID>#<number of the broken image>")
    r.open_field(rec)
    if not is_empty(rec.get("build")):
        if isinstance(rec["build"], list):
            for i, recipe in enumerate(rec["build"]):
                r.recipe(f"build[{i}]", recipe, rec.get("id"))
        else:
            r.err("build", "build", "must be a list of routes, the first is the one built")
    class_part(r, rec)
    expected_part(r, rec)
    requires_lists(r, rec, rec.get("id"))
    for i, recipe in enumerate(as_list(rec.get("build"))):   # a route may carry its own lists, which replace the case's for it
        if isinstance(recipe, dict):
            requires_lists(r, recipe, rec.get("id"), f"build[{i}].")
    if "files" in rec:
        files = rec["files"]
        if not isinstance(files, list) or not files:
            r.err("files", "files", "must be a non-empty list of {role[, case]}")
        else:
            for i, f in enumerate(files):
                if not (isinstance(f, dict) and is_str(f.get("role")) and set(f) <= {"role", "case"}):
                    r.err("files", f"files[{i}]", f"needs role (and optionally case): {json.dumps(f)[:60]}")
                    continue
                if f["role"] not in FILE_ROLES and f"`{f['role']}`" not in ctx.rules:
                    r.err("files", f"files[{i}].role", f"{f['role']!r} is not one of {', '.join(FILE_ROLES)}, nor named in rules.md")
                if "case" in f:
                    r.link(f"files[{i}].case", f["case"], ("case",))
    if "device" in rec:
        dev = rec["device"]
        if not (isinstance(dev, dict) and set(dev) <= {"sector_size", "length"} and dev):
            r.err("device", "device", "must be {sector_size, length}")
        else:
            if "sector_size" in dev and not (is_int(dev["sector_size"]) and dev["sector_size"] > 0):
                r.err("device", "device.sector_size", "must be a positive integer")
            if "length" in dev and not (is_str(dev["length"]) or (is_int(dev["length"]) and dev["length"] > 0)):
                r.err("device", "device.length", "must be bytes or a description")
    if "reader_parameters" in rec and not (isinstance(rec["reader_parameters"], dict) and rec["reader_parameters"]):
        r.err("field-type", "reader_parameters", "must be a non-empty object")
    if "lookup" in rec:
        if not isinstance(rec["lookup"], list) or not rec["lookup"]:
            r.err("lookup", "lookup", "must be a non-empty list")
        else:
            for i, v in enumerate(rec["lookup"]):
                ok = isinstance(v, dict) and is_str(v.get("name")) and (
                    (set(v) == {"name", "opens"} and is_str(v["opens"])) or (set(v) == {"name", "absent"} and v["absent"] is True))
                if not ok:
                    r.err("lookup", f"lookup[{i}]", f"needs name and opens, or name and absent: true: {json.dumps(v)[:60]}")
    if "variants" in rec:
        if not isinstance(rec["variants"], list):
            r.err("variants", "variants", "must be a list")
        else:
            for i, v in enumerate(rec["variants"]):
                if not (isinstance(v, dict) and len(v) == 2 and "values" in v and ("setting" in v or "prose" in v or "see" in v)
                        and isinstance(v["values"], list) and v["values"] and all(is_str(x) for x in v["values"])):
                    r.err("variants", f"variants[{i}]", f"needs setting (or prose, or see) and a non-empty values list: {json.dumps(v)[:60]}")
                elif "prose" in v and all(CASE_ID_REF.search(x) for x in v["values"]):
                    r.err("variants", f"variants[{i}].prose", "every value points at another case: a cross-reference is a `see` "
                                                              "variant (record-format section 5), not a choice")
                elif "see" in v and not is_str(v["see"]):
                    r.err("variants", f"variants[{i}].see", "must be a non-empty string")
                elif "setting" in v and not (is_str(v["setting"]) and (OPTION_KEY.match(v["setting"]) or v["setting"] == "mount")):
                    r.err("variants", f"variants[{i}].setting", f"{json.dumps(v['setting'])[:50]} is not an option key "
                                                                "'<tool>:<option>' or 'mount'; a variant no option chooses goes under 'prose'")
                elif "setting" in v and ctx.keys is not None and v["setting"] != "mount" and v["setting"] not in ctx.keys:
                    r.err("option-key", f"variants[{i}].setting", f"{v['setting']} is not a key of keys.tsv (record-format section 5)")
                elif "prose" in v and not is_str(v["prose"]):
                    r.err("variants", f"variants[{i}].prose", "must be a non-empty string")
    varied_pinned(r, rec)
    base_in_requires(r, rec)


def lint_recipe(rec, ctx, r):
    if id_kind(str(rec.get("id"))) != "recipe":
        r.err("id", "id", f"{rec.get('id')!r} is not a writer recipe ID <FS>-R-<NNN>")
    for key in sorted(set(rec) - RECIPE_FIELDS):
        r.err("field-unknown", key, "not a field of the writer recipe")
    for key in ("what", "writer", "options", "pointers", "forms"):
        if key not in rec or rec[key] in (None, ""):
            r.err("field-missing", key, "required on every recipe")
    for key in ("what", "notes"):
        if key in rec and not isinstance(rec[key], str):
            r.err("field-type", key, "must be a string")
    if "writer" in rec:
        r.writer_name("writer", rec["writer"])
    if "options" in rec and not isinstance(rec["options"], list):
        r.err("field-type", "options", "must be a list")
    if "pointers" in rec:
        r.strings("pointers", rec["pointers"])
    if "forms" in rec:
        r.links("forms", rec["forms"], ("case",))


def lint_ledger(rec, ctx, r):
    if id_kind(str(rec.get("id"))) != "ledger":
        r.err("id", "id", f"{rec.get('id')!r} is not a ledger ID <FS>-V-<NNN>")
    for key in sorted(set(rec) - set(LEDGER_FIELDS)):
        r.err("field-unknown", key, "the ledger schema is fixed; anything else goes in notes")
    for key in LEDGER_FIELDS:
        if key not in rec:
            r.err("field-missing", key, "the ledger schema is fixed: every field is present")
    if "change_key" in rec and not is_str(rec["change_key"]):
        r.err("field-type", "change_key", "must be a non-empty string")
    if "notes" in rec and not isinstance(rec["notes"], str):
        r.err("field-type", "notes", "must be a string")
    if "cases" in rec:
        names = rec["cases"] if isinstance(rec["cases"], list) else []
        r.links("cases", [v for v in names if not is_str(v) or id_kind(v)] if names else rec["cases"], ("case",))
        for i, v in enumerate(names):
            if is_str(v) and not id_kind(v):       # a candidate's key, until step 5 names it
                r.candidate(f"cases[{i}]", v)
    if "recorded_as" in rec:
        r.vocab("recorded_as", rec["recorded_as"], RECORDED_AS)
    mig = rec.get("migration")
    if "migration" in rec and not (mig in ("none", "on-mount", "on-first-write") or (is_str(mig) and re.match(r"^explicit:\s*\S", mig))):
        r.err("vocab", "migration", f"{json.dumps(mig)[:40]} is not none, on-mount, on-first-write or 'explicit: <command>'")
    if "driver_needed" in rec and not is_str(rec["driver_needed"]):
        r.err("field-type", "driver_needed", "must be latest, none, or the release (era) of the older writer")
    if rec.get("recorded_as") == "none" and rec.get("driver_needed") not in (None, "none"):
        r.err("ledger", "driver_needed", "a row closed as recorded_as none has driver_needed none")
    if rec.get("recorded_as") == "older-driver" and rec.get("driver_needed") in ("none", "latest"):
        r.err("ledger", "driver_needed", "older-driver names the release (era) of the older writer")
    if "pointers" in rec:
        r.strings("pointers", rec["pointers"])


def lint_records(path, kind, ctx, images, report):
    name = path.name
    seen, previous, records = {}, None, []
    for number, rec in read_jsonl(path, report):
        rid = rec.get("id")
        r = Rec(report, name, number, rid if isinstance(rid, str) else "?", ctx)
        records.append((number, rec, r))
        if not is_str(rid):
            r.err("id", "id", "missing or not a string")
            continue
        if rid in seen:
            r.err("id-dup", "id", f"duplicate of line {seen[rid]}")
        seen.setdefault(rid, number)
        if previous is not None and rid < previous:
            r.err("sort", "id", f"out of order after {previous} (every catalog .jsonl is sorted by ID)")
        previous = rid if previous is None or rid > previous else previous
        {"cases": lint_case, "recipes": lint_recipe, "ledger": lint_ledger}[kind](rec, ctx, r)
    if kind == "cases":
        own = {}
        for _, rec, r in records:
            if casebook.parse(r.rid):
                own.setdefault(r.rid, r)
        case_set(own, ctx)
        if ctx.whole:
            manifests = read_manifests(images, report) if images else None
            if images:
                check_images(own, manifests, ctx, report)
            check_answers(own, ctx, manifests)
            check_readers(own, ctx)
        check_gaps(own, ctx, images, report)
    if kind == "ledger":
        ledger_rows(records, ctx)
    return len(records)


def once(groups, own, rule, say):
    """One problem per case of a group beyond its first; in a unit's file the unit's case, since the catalog's was there before."""
    for key, members in groups.items():
        members = sorted(set(members))
        if len(members) > 1:
            for m in [x for x in members[1:] if x in own] or [x for x in members[:1] if x in own]:
                other = next(x for x in members if x != m)
                own[m].err(rule, "", say(key, other))


def case_set(own, ctx):
    """What the rule book counts over the cases of a format: numbers, sentences, guards, checks."""
    numbers, sentences, guards, checks = {}, {}, {}, {}
    for rid, rec in ctx.recs["case"].items():
        p = casebook.parse(rid)
        if not p:
            continue
        numbers.setdefault((p[0], p[2], p[3]), []).append(rid)
        if is_str(rec.get("mistake")):
            sentences.setdefault(folded(rec["mistake"]), []).append(rid)
        guard, check = rec.get("guard"), rec.get("check")
        if p[1] == "GRD" and isinstance(guard, dict) and guard.get("kind") in casebook.GUARD_KINDS:
            kind, structure = guard["kind"], folded(guard.get("structure") or "")
            if kind == "escape":
                guards.setdefault("guard escape in the format", []).append(rid)
            elif structure:
                bound = f" at the {guard.get('bound')}" if kind in casebook.BOUNDED else ""
                guards.setdefault(f"guard {kind}{bound} of {structure}", []).append(rid)
        if p[1] == "CHK" and isinstance(check, dict) and check.get("kind") in casebook.CHECK_KINDS:
            if check["kind"] == "magic" and not is_str(check.get("of")):
                checks.setdefault("check magic in the format", []).append(rid)
            elif is_str(check.get("of")):
                checks.setdefault(f"check {check['kind']} of {folded(check['of'])}", []).append(rid)
    once(numbers, own, "number", lambda key, other: f"{other} has this number of the area: a number is used once per area, whatever the class")
    once(sentences, own, "same-mistake", lambda key, other: f"the same sentence as {other}: one sentence, one case")
    once({**guards, **checks}, own, "limit", lambda key, other: f"a second {key}, after {other}: the rule book allows one")
    earlier = {}
    for row in ctx.candidates.values():
        for name in re.split(r"[,\s]+", row["old"]):
            p = casebook.parse(name.split("#")[0])
            q = casebook.parse(row["into"]) if row.get("into") else None
            if p and name != row["into"] and not (q and (q[0], q[2], q[3]) == (p[0], p[2], p[3])):  # a class change keeps its number (case-rules.md:36)
                earlier.setdefault((p[0], p[2], p[3]), name)
    for rid, r in own.items():
        p = casebook.parse(rid)
        if (p[0], p[2], p[3]) in earlier:
            r.err("number", "id", f"candidates.tsv has {earlier[p[0], p[2], p[3]]}: the number of an earlier case is not used again")


def read_manifests(folder, report):
    """[(slug, file name, [case names], [case entries])] of the manifests in the folder"""
    out = []
    for f in sorted(Path(folder).glob("*.manifest.json")):
        try:
            data = json.loads(read_text(f))
        except json.JSONDecodeError as error:
            report.add(f.name, 1, "-", "json", "", f"not JSON ({error})")
            continue
        expect = data.get("expect") or {}
        entries = [c for c in expect.get("cases") or [] if isinstance(c, dict)]
        out.append((data.get("fixture") or f.name[:-len(".manifest.json")], f.name, [c.get("id") for c in entries], entries))
    return out


def tsv_value(value):
    """A value of expect.tsv as expect.py reads it: JSON where it is JSON, else the text."""
    try:
        return json.loads(value)
    except ValueError:
        return value


def check_answers(own, ctx, manifests):
    """One answer in three places (NOTE-12c 1): expected.result and expected.basis of the record, the manifests' entries (None: --images not
    given) and the rows of expect.tsv."""
    said = {}   # {case: [(key, value, where)]}
    for slug, file, _, entries in manifests or ():
        for e in entries:
            for key in ("result", "basis"):
                if e.get(key) not in (None, ""):
                    said.setdefault(e.get("id"), []).append((key, e[key], f"manifest {file}"))
    path = ctx.folder / "expect.tsv"
    if path.is_file():
        head, rows = read_tsv(path)
        col = {c: i for i, c in enumerate(head)}
        if not {"fixture", "case", "key", "value"} <= set(col):
            raise ValueError(f"{path}: the columns are {' '.join(head)}, not fixture case key value why")
        for n, cells in rows:
            cells += [""] * (len(head) - len(cells))
            key, value = cells[col["key"]], tsv_value(cells[col["value"]])
            if key in ("result", "basis") and value not in ("-", ""):
                said.setdefault(cells[col["case"]], []).append((key, value, f"expect.tsv:{n} ({cells[col['fixture']]})"))
    for rid, r in own.items():
        exp = ctx.recs["case"][rid].get("expected")
        exp = exp if isinstance(exp, dict) else {}
        for key, value, where in said.get(rid, ()):
            if not is_empty(exp.get(key)) and value != exp[key]:
                r.err(f"{key}-differs", f"expected.{key}", f"{where} says {value}, the record {exp[key]}: one answer in three places (NOTE-12c 1)")


def check_images(own, manifests, ctx, report):
    """Every case has an image, a broken one an image of its own with its name; every fixture serves a case."""
    held, slugs = {}, {m[0] for m in manifests}
    for slug, file, ids, _ in manifests:
        second = slug.endswith("-unlocked") and slug.removesuffix("-unlocked") in slugs      # the same image read with its keys (fixture.md section 9)
        known = [i for i in ids if i in own]
        for i in ids:
            if i not in own:
                report.add(file, 1, slug, "link-missing", "expect.cases", f"{i} is no case of cases.jsonl")
        if not known and not second:
            report.add(file, 1, slug, "image", "expect.cases", "the fixture holds no case")
        broken = [i for i in known if casebook.is_broken(i)]
        if len(broken) > 1:
            report.add(file, 1, slug, "image", "expect.cases", f"holds {len(broken)} broken cases ({', '.join(broken)}): each has an image of its own")
        for i in () if second and casebook.class_of(slug.removesuffix("-unlocked").upper()) else dict.fromkeys(known):
            held.setdefault(i, []).append(slug)
    for rid, r in own.items():
        slugs = held.get(rid, [])
        if not slugs:
            if not ctx.gap(rid, "image"):
                r.err("image", "", "no fixture has it in expect.cases (or a row `image` in gaps.tsv)")
        elif casebook.is_broken(rid) and slugs != [rid.lower()]:
            if not ctx.gap(rid, "split"):
                if len(slugs) > 1:
                    r.err("split", "", f"{len(slugs)} images hold it ({', '.join(slugs)}): one broken image, one case (or a row `split` in gaps.tsv)")
                else:
                    r.err("slug", "", f"its image is {slugs[0]}, not {rid.lower()}")


def check_readers(own, ctx):
    """readers.tsv against the class (case-rules D): who read the image. One outside reader is enough for a valid form that a writer makes; one that no writer makes
    has two, or one working system where the answer is clear (`basis` written or defined). A broken form has two, or the driver that defines the format. A run `listing only` compared no data and does not count."""
    rows = {}
    for row in casebook.table(ctx.folder / "readers.tsv", casebook.READER_COLUMNS):
        rows.setdefault(row["case"], []).append(row)
    for rid, r in own.items():
        mine, rec = rows.get(rid, []), ctx.recs["case"][rid]
        expected = rec.get("expected") if isinstance(rec.get("expected"), dict) else {}
        want = expected.get("result") or "reads-as-valid"
        right = [x for x in mine if x["origin"] in casebook.OUTSIDE and x["role"] == "reader" and not x["run"].startswith("listing only") and ("reads-as-valid" if x["result"] in READS else x["result"]) == want]
        system = any(x["origin"] == "system" for x in right)
        if casebook.is_broken(rid):
            outside = [x for x in mine if x["origin"] in casebook.OUTSIDE and (x["role"] == "reader" or x["shows"])]
            programs = {x["reader"].casefold() for x in outside}
            lack = "two outside readers" if len(programs) < 2 else "an outside program that reads files" if not any(x["role"] == "reader" for x in outside) else None
            if lack and ctx.folder.name in ONE_READER:
                lack = None if system else f"a working system that gave {want} (one reader is enough for this format)"
            if lack and ctx.folder.name in LINUX_DEFINES and any(x["reader"].casefold() == "linux" for x in right):
                lack = None
            if lack and not (ctx.gap(rid, "readers") or "image" in ctx.gap_fields.get(rid, ())):
                r.err("readers", "", f"readers.tsv lacks {lack}: it has {', '.join(sorted(programs)) or 'none'} (a checker counts when `shows` says what it "
                                     "found; or a row `readers` in gaps.tsv)")
        else:
            build = rec.get("build") if isinstance(rec.get("build"), list) else []
            written = any(isinstance(b, dict) and b.get("by") == "writer" for b in build)
            clear = expected.get("basis") in ("written", "defined")
            programs = {x["reader"].casefold() for x in right}
            if not programs:
                lack = f"no outside reader that gave {want}"
            elif not written and len(programs) < 2 and not (system and clear):
                lack = f"only {', '.join(programs)} that gave {want}: a form that no writer makes has two outside readers, or a working system where `basis` is written or defined"
            else:
                continue
            if not (ctx.gap(rid, "readers") or "image" in ctx.gap_fields.get(rid, ())):
                r.err("readers", "", f"readers.tsv has {lack} (or a row `readers` in gaps.tsv)")


def number(text):
    try:
        return float(text)
    except ValueError:
        return None


def check_gaps(own, ctx, images, report):
    """gaps.tsv: every row names a case and something that it lacks; with --done there is none."""
    seen = set()
    rows = [g for g in ctx.gaps if g[5]]
    for file, line, rid, field, _, _ in rows:
        r = Rec(report, file, line, rid or "?", ctx)
        if (rid, field) in seen:
            r.err("id-dup", field, "listed twice")
        seen.add((rid, field))
        needed = ctx.needed.get(rid, ())
        if rid not in own:
            r.err("link-missing", field, f"{rid or 'the empty name'} is no case of {'cases.jsonl' if ctx.whole else 'this file'}")
        elif not (field in ("image", "split") and not (ctx.whole and images)) and not (field == "readers" and not ctx.whole) \
                and not any(n == field or n.startswith(field + ".") for n in needed):
            r.err("gap-stale", field, "the case does not lack it: remove the row")
    if ctx.done and rows:
        report.add(rows[0][0], rows[0][1], rows[0][2], "gap-open", "", f"{len(rows)} gap(s) left; a finished set has none")
    if ctx.done and ctx.whole and not images:
        print("note: images not checked; pass --images images/<fs>", file=sys.stderr)


def near(ctx, share):
    """Pairs of cases whose sentences share much, the most alike first: [(share, ID, ID)]. A word weighs more the fewer sentences have it."""
    words = {rid: set(folded(rec["mistake"]).split()) for rid, rec in sorted(ctx.recs["case"].items()) if is_str(rec.get("mistake"))}
    count = Counter(w for ws in words.values() for w in ws)
    weight = {w: math.log(1 + len(words) / n) for w, n in count.items()}
    ids, out = list(words), []
    for i, a in enumerate(ids):
        for b in ids[i + 1:]:
            both = sum(weight[w] for w in words[a] & words[b])
            if both and both / sum(weight[w] for w in words[a] | words[b]) >= share:
                out.append((both / sum(weight[w] for w in words[a] | words[b]), a, b))
    return sorted(out, key=lambda x: (-x[0], x[1:]))


def ledger_rows(records, ctx):
    keys, named = {}, set()
    for number_, rec, r in records:
        key = rec.get("change_key")
        if is_str(key):
            if key in keys:
                r.err("ledger", "change_key", f"same change point as line {keys[key]}: one row per change point")
            keys.setdefault(key, number_)
        named.update(c for c in as_list(rec.get("cases")) if isinstance(c, str))
    if ctx.done and records:
        for cid, case in sorted(ctx.recs["case"].items()):
            if any(str(b.get("era")).startswith("older:") for b in routes(case)) and cid not in named:
                records[0][2].report.add("ledger.jsonl", 0, cid, "ledger", "", "a case that an older writer makes is named in no ledger row")


def lint_tsv(path, kind, ctx, report):
    header, rows = read_tsv(path)
    name, want = path.name, TSV_COLUMNS[kind]
    if tuple(header) != tuple(want):
        report.add(name, 1, "-", "tsv-header", "", f"header must be {' '.join(want)}, got {' '.join(header)}")
        return len(rows)
    unique = {"variation": want[:3], "map": want[:2], "areas": want[:1], "names": ("old", "number", "old_image", "new"), "readers": want[:4] + ("run",)}[kind]
    seen, good = {}, []
    for number_, cells in rows:
        if len(cells) != len(want):
            report.add(name, number_, "-", "tsv-row", "", f"{len(cells)} column(s), expected {len(want)}")
            continue
        row = dict(zip(want, (c.strip() for c in cells)))
        key = tuple(row[k] for k in unique)
        r = Rec(report, name, number_, "|".join(key), ctx)
        good.append((row, r))
        if key in seen:
            r.err("id-dup", "", f"duplicate of line {seen[key]}")
        seen.setdefault(key, number_)
        {"variation": variation_row, "map": map_row, "areas": area_row, "names": name_row, "readers": reader_row}[kind](row, r)
    if kind == "variation":
        variation_table(good, name, ctx, ctx.done, report)
    if kind == "areas":
        old = {}
        for row, r in good:
            for word in casebook.listed(row["old"]):
                if old.setdefault(word, row["area"]) != row["area"]:
                    r.err("area", "old", f"{word} also went to {old[word]}")
    return len(rows)


def map_row(row, r):
    ids = casebook.listed(row["cases"])
    if ids == ["not-relevant"]:
        if not row["not_relevant_reason"]:
            r.err("map", "not_relevant_reason", "not-relevant without a reason")
        return
    if not ids and not row["not_relevant_reason"] and r.ctx.done:
        r.err("map", "cases", "maps to no case or candidate and gives no reason")
    for i, v in enumerate(ids):
        r.link(f"cases[{i}]", v, ("case",)) if id_kind(v) else r.candidate(f"cases[{i}]", v)


def area_row(row, r):
    if not AREA_WORD.match(row["area"]) or row["area"] == "INV":
        r.err("area", "area", f"{row['area']!r} is not one word of capital letters and digits")
    if not row["structure"]:
        r.err("field-missing", "structure", "says what the area is about")


def name_row(row, r):
    image = not row["old"] and row["old_image"]        # the row of an image alone: a removed one, or one that no case is named after
    if not image and (not OLD_NAME.match(row["old"]) or "#" in row["old"]):
        r.err("names", "old", f"{row['old']!r} is no name <ID>")
    if row["number"] and not row["number"].isdigit():
        r.err("names", "number", f"{row['number']!r} is no number; empty for a whole case")
    if row["new"] == "-":
        if not row["reason"]:
            r.err("names", "reason", "a removed one says why")
    elif image and not row["new"]:
        if not row["new_image"]:
            r.err("names", "new_image", "an image that stays has a name")
    elif row["new"] not in r.ctx.recs["case"] and row["new"] not in {n for c in r.ctx.candidates.values() for n in re.split(r"[,\s]+", c["old"])}:
        r.err("link-missing", "new", f"{row['new']!r} is no case, and no earlier case of candidates.tsv")


def reader_row(row, r):
    r.link("case", row["case"], ("case",))
    for k in ("image", "reader", "version", "run"):
        if not row[k]:
            r.err("field-missing", k, "empty")
    r.vocab("origin", row["origin"], ORIGINS)
    r.vocab("role", row["role"], READER_ROLES)
    r.vocab("result", row["result"], CHECKER if row["role"] == "checker" else READER)
    for k in ("seconds", "memory_mb"):
        if row[k] and number(row[k]) is None:
            r.err("readers", k, f"{row[k]!r} is no number")
    if row["result"] == "hangs" and not row["seconds"]:
        r.err("readers", "seconds", "a hang is recorded with the limit it ran into")


def lint_causes(path, ctx, report):
    """causes.md: a table with the key in backticks in the first column, each key once, with its letter and its source"""
    rows = read_causes(path)
    if rows is None:
        report.add(path.name, 1, "-", "cause", "", "no table with the columns Key and Kind (model in rules-template.md)")
    seen = {}
    for line, key, kind, source in rows or []:
        r = Rec(report, path.name, line, key, ctx)
        if key in seen:
            r.err("id-dup", "", f"duplicate of line {seen[key]}")
        seen.setdefault(key, line)
        r.vocab("Kind", kind, casebook.CAUSES)
        if not source:
            r.err("cause", "Source", "a cause without a source")
    return len(rows or [])


def variation_row(row, r):
    dim, kind = row["dimension"], row["kind"]
    for k in ("object", "dimension", "class", "kind"):
        if not row[k]:
            r.err("field-missing", k, "empty")
    if dim and dim != "members" and dim not in DIMENSIONS:
        r.err("vocab", "dimension", f"{dim!r} is not members or one of {', '.join(DIMENSIONS)}")
    if kind and kind not in VAR_KINDS:
        return r.err("vocab", "kind", f"{kind!r} is not one of {', '.join(VAR_KINDS)}")
    ids = casebook.listed(row["ids"])
    if dim == "members":
        if kind != "n/a" or ids:
            r.err("variation", "members", "a members row lists structs in class, with kind n/a and no ids")
        elif row["class"].strip() == "-" and not row["basis"].strip():
            r.err("variation", "basis", "a members row of `-` (an object with no struct of its own) says in basis where its structs live")
    elif kind == "n/a":
        if not row["basis"] or row["basis"].lower().startswith("not considered"):
            r.err("variation", "basis", "n/a needs a reason in basis ('not considered' is not one)")
    else:
        if not ids:
            r.err("variation", "ids", "a class names a case or a candidate: ids is empty")
        if not row["basis"]:
            r.err("variation", "basis", "say what defines the class: a pointer or a writer")
        if kind and ids and not any(bool(id_kind(v)) == (kind == "case") for v in ids):
            r.err("variation", "kind", f"is {kind}, but ids names no {kind}")
    for i, v in enumerate(ids):
        r.link(f"ids[{i}]", v, ("case",)) if id_kind(v) else r.candidate(f"ids[{i}]", v)


def variation_table(good, name, ctx, done, report):
    """per object: every dimension slug has a row, one `typical:` class per dimension with classes; with done, the members cover
    the structs of the on-disk anchors exactly once"""
    objects = {}
    for row, r in good:
        objects.setdefault(row["object"], []).append(row)
    member_of = {}
    for obj, rows in sorted(objects.items()):
        for dim in DIMENSIONS:
            mine = [x for x in rows if x["dimension"] == dim]
            classes = [x for x in mine if x["kind"] != "n/a"]
            if not mine:
                report.add(name, 0, obj, "variation", dim, "no row for this dimension (classes, or n/a with a reason)")
            elif classes and sum(1 for x in classes if x["class"].startswith("typical:")) != 1:
                report.add(name, 0, obj, "variation", dim, "needs exactly one class starting 'typical:'")
        for x in rows:
            if x["dimension"] == "members":
                for st in (t.strip() for t in x["class"].split(",") if t.strip() and t.strip() != "-"):   # `-`: no struct of its own
                    member_of.setdefault(st, []).append(obj)
    if not done:
        return
    structs = struct_names(ctx.anchors_dir, report, struct_column(ctx.folder.name))
    for st in sorted(structs):
        objs = member_of.get(st, [])
        if len(objs) != 1:
            report.add(name, 0, st, "variation", "members", f"struct of the on-disk anchors is a member of {len(objs)} object(s)"
                       + (f": {', '.join(objs)}" if objs else "") + "; it belongs to exactly one")
    for st in sorted(set(member_of) - structs) if structs else []:
        report.add(name, 0, st, "variation", "members", "member is no struct of the on-disk anchors")


def struct_column(fs):
    """Which column of the format's struct-field anchors names the structure: the plug-in's STRUCT_COLUMN, `group` when it has none."""
    column = getattr(gitrel.load_plugin(fs), "STRUCT_COLUMN", "group")
    if column not in ("item", "group"):
        raise gitrel.Fail(f"corpus-{fs}/scripts/plugin.py: STRUCT_COLUMN is {column!r}, not 'item' or 'group'")
    return column


def struct_names(folder, report, column="group"):
    """The structures: `column` of the on-disk anchor rows whose value is offset:size (struct fields, spec layout rows)."""
    at = ("item", "group").index(column)
    names = set()
    files = sorted(folder.glob("*.tsv")) if folder.is_dir() else []
    if not files:
        print(f"note: no on-disk anchor lists in {folder} (run the extract scripts first); struct membership not checked",
              file=sys.stderr)
    for f in files:
        header, rows = read_tsv(f)
        if header[:3] != ["item", "group", "value"]:
            report.add(f.name, 1, "-", "tsv-header", "", "anchor list header must start item group value")
            continue
        names.update(c[at] for _, c in rows if len(c) > 2 and re.match(r"^b?[\d?]+:\d+", c[2]) and c[at])
    return names


def lint_sources(path, ctx, done, report):
    name = path.name
    try:
        data = json.loads(read_text(path))
    except json.JSONDecodeError as error:
        report.add(name, 1, "-", "json", "", f"not JSON ({error})")
        return 0
    authority = data.get("authority") if isinstance(data, dict) else None
    sources = data.get("sources") if isinstance(data, dict) else data
    r = Rec(report, name, 1, "sources", ctx)
    if not isinstance(sources, list):
        r.err("sources", "", "must be a list of sources (or an object with a 'sources' list)")
        return 0
    names = []
    for i, s in enumerate(sources):
        w = f"sources[{i}]"
        if not isinstance(s, dict):
            r.err("sources", w, "must be an object")
            continue
        if not is_str(s.get("name")):
            r.err("sources", w, "no name")
        else:
            names.append(s["name"])
            w = f"{s['name']}"
        r.vocab(f"{w}.kind", s.get("kind"), SOURCE_KINDS)
        if s.get("kind") == "git":
            for k in ("repo", "tag") + (("commit",) if done else ()):
                if not is_str(s.get(k)):
                    r.err("sources", f"{w}.{k}", "missing")
        if s.get("kind") in ("git", "archive", "document") and not (isinstance(s.get("paths"), list) and s["paths"]) \
                and not s.get("revisions"):
            r.err("sources", f"{w}.paths", "must be a non-empty list")
    writers = data.get("writers") if isinstance(data, dict) else None
    if writers is not None and not isinstance(writers, list):
        r.err("sources", "writers", "must be a list of {writer, option, role, era, pointer[, via, paths, until]}")
    seen = {}
    for j, wr in enumerate(writers if isinstance(writers, list) else []):
        w = f"writers[{j}]"
        if not (isinstance(wr, dict) and set(WRITER_KEYS) <= set(wr) <= set(WRITER_KEYS + WRITER_OPTIONAL)
                and all(isinstance(wr[k], str) for k in WRITER_KEYS)):
            r.err("sources", w, f"must be an object with the strings {', '.join(WRITER_KEYS)} and optionally "
                                f"{', '.join(WRITER_OPTIONAL)}, got {json.dumps(wr)[:60]}")
            continue
        if "via" in wr and not is_str(wr["via"]):
            r.err("sources", f"{w}.via", "must be a non-empty string: how the writer reaches the format")
        if "paths" in wr and not (isinstance(wr["paths"], list) and wr["paths"] and all(is_str(p) for p in wr["paths"])):
            r.err("sources", f"{w}.paths", "must be a non-empty list of source paths")
        if "until" in wr and not is_str(wr["until"]):
            r.err("sources", f"{w}.until", "must be a non-empty string: the last release that has the writer")
        wr = {k: wr[k].strip() for k in WRITER_KEYS}
        rw = Rec(report, name, 1, f"{wr['writer']}|{wr['option']}", ctx)
        key = (wr["writer"], wr["option"])
        if key in seen:
            rw.err("id-dup", w, f"duplicate of writers[{seen[key]}]")
        seen.setdefault(key, j)
        for k in ("writer", "role", "era") + (("pointer",) if done else ()):
            if not wr[k]:
                rw.err("field-missing", f"{w}.{k}", "empty")
        if wr["role"]:
            rw.vocab(f"{w}.role", wr["role"], ROLES)
    if authority is None and done:
        r.err("sources", "authority", "sources.json names one authority and its class")
    elif authority is not None:
        aname = authority.get("name") if isinstance(authority, dict) else authority
        if aname not in names:
            r.err("sources", "authority", f"{aname!r} is not a source of this file")
        if isinstance(authority, dict):
            r.vocab("authority.class", authority.get("class"), AUTHORITY_CLASS)
    return len(sources)


def lint_readme(path, ctx, report):
    """README.md (conventions section 1): its `##` sections are exactly README_SECTIONS in order, and Features has one line per area, which
    starts with the area in backticks: every area that a case has, none that neither a case nor areas.tsv has"""
    name, lines = path.name, read_text(path).split("\n")
    heads = [(n, l[3:].strip()) for n, l in enumerate(lines, 1) if l.startswith("## ")]
    r = Rec(report, name, 1, "README", ctx)
    if [h for _, h in heads] != list(README_SECTIONS):
        r.err("readme", "sections", f"the `##` sections must be {', '.join(README_SECTIONS)} in this order; found "
                                    f"{', '.join(h for _, h in heads) or 'none'}")
    used = {casebook.parse(rid)[2] for rid in ctx.recs["case"] if casebook.parse(rid)}
    at = next((i for i, (_, h) in enumerate(heads) if h == "Features"), None)
    if at is None:
        return 1
    first, end = heads[at][0], heads[at + 1][0] - 1 if at + 1 < len(heads) else len(lines)
    named = {}
    for n, line in enumerate(lines[first:end], first + 1):
        m = re.match(r"^\s*[-*|]\s*(?:\*\*)?`([^`]+)`", line)
        if m:
            if m[1] in named:
                Rec(report, name, n, m[1], ctx).err("readme", "Features", f"a second line for this area, after line {named[m[1]]}")
            named.setdefault(m[1], n)
    for p in sorted(used - set(named)):
        Rec(report, name, first, p, ctx).err("readme", "Features", f"{p} has cases but no line")
    for p in sorted(set(named) - used - (ctx.areas or set())):
        Rec(report, name, named[p], p, ctx).err("readme", "Features", f"{p} is no area of areas.tsv and has no case")
    return 1


def lint_rules(path, ctx, report):
    """rules.md: the header names the record-format version the catalog follows, and it is the current one"""
    text = read_text(path)
    m = re.search(r"record format:?\**:?\s*version\s+(\d+)", text, re.IGNORECASE)
    r = Rec(report, path.name, text[:m.start()].count("\n") + 1 if m else 1, "rules", ctx)
    if not m:
        r.err("rules-version", "header", f"names no record-format version ('**Record format:** version {RECORD_FORMAT}')")
    elif int(m.group(1)) != RECORD_FORMAT:
        r.err("rules-version", "header", f"follows record-format version {m.group(1)}, this lint checks {RECORD_FORMAT}")
    return 1


def die(message):
    print(message, file=sys.stderr)
    sys.exit(2)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("files", nargs="+")
    ap.add_argument("--done", action="store_true")
    ap.add_argument("--images")
    ap.add_argument("--near", nargs="?", type=float, const=0.6)
    ap.add_argument("--catalog")
    ap.add_argument("--anchors")
    ap.add_argument("--kind", choices=sorted({*FILES.values(), "writer-recipes"}), type=lambda k: "recipes" if k == "writer-recipes" else k)
    ap.add_argument("--verbose", action="store_true")
    ap.add_argument("--report")
    a = ap.parse_args()
    report, total = Report(), 0
    if a.images and not Path(a.images).is_dir():
        die(f"{a.images}: no such folder")
    files = []
    for f in map(Path, a.files):
        files += [f / n for n in FILES if (f / n).is_file()] if f.is_dir() else [f]
        if f.is_dir() and not (f / "cases.jsonl").is_file():
            die(f"{f}: no cases.jsonl")
    for path in files:
        kind = a.kind or FILES.get(path.name)
        if not kind:
            die(f"{path}: not a catalog file name; pass --kind")
        if not path.is_file():
            die(f"{path}: not found")
        folder = a.catalog or path.parent
        try:
            ctx = Ctx(folder, kind, path, a.done, a.anchors or gitrel.lists_dir(folder, "on-disk"))
            targets = Counter(i.split("-")[0] for k in KINDS.values() for i in ctx.recs[k])
            ctx.target = targets.most_common(1)[0][0] if targets else None
            if kind in KINDS:
                total += lint_records(path, kind, ctx, a.images, report)
                if kind == "cases" and a.near is not None:
                    for share, x, y in near(ctx, a.near):
                        print(f"{share:.2f}\t{x}\t{y}\t{ctx.recs['case'][x]['mistake']}\t{ctx.recs['case'][y]['mistake']}")
            elif kind == "sources":
                total += lint_sources(path, ctx, a.done, report)
            elif kind in ("readme", "rules", "causes"):
                total += {"readme": lint_readme, "rules": lint_rules, "causes": lint_causes}[kind](path, ctx, report)
            else:
                total += lint_tsv(path, kind, ctx, report)
        except UnicodeDecodeError as error:
            die(f"{path}: not UTF-8 ({error})")
        except ValueError as error:      # a table beside the file with other columns
            die(str(error))
    rules = Counter(item[3] for item in report.items)
    where = ""
    if report.items and a.verbose:
        print("\n".join(report.lines()))
    elif report.items:
        rep = Path(a.report) if a.report else gitrel.work_dir(a.catalog or files[0].parent) / "lint-report.txt"
        rep.parent.mkdir(parents=True, exist_ok=True)
        rep.write_text("\n".join(report.lines()) + "\n", encoding="utf-8")
        where = f"; details in {rep}"
    print(f"{total} record(s), {len(report.items)} problem(s)" + (": " + ", ".join(f"{k}={v}" for k, v in sorted(rules.items())) if rules else "") + where,
          file=sys.stderr)
    sys.exit(1 if report.items else 0)


if __name__ == "__main__":
    try:
        main()
    except gitrel.Fail as error:      # a plug-in that cannot be used
        sys.exit(f"lint-catalog: {error}")
