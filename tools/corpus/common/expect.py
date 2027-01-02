#!/usr/bin/env python3
"""The `expect` block of a fixture's manifest (fixture.md section 3.1): what a right reader does with the disk, and which case each
answer belongs to. Derived from the fixture's build log, view and tally and from the tables of catalog/<format>/; what no source
says is left out and listed, never guessed.

Usage:
    python tools/corpus/common/expect.py images/<format>|<slug>.manifest.json ... [--catalog DIR] [--sidecars DIR ...] [--table FILE]
           [--out DIR] [--report FILE] [--check] [--one-answer] [--verbose]

--catalog    the catalog's folder (default: catalog/<format> of the checkout that holds the manifest)
--sidecars   more folders that hold the views and tallies, plain or .zst; a file counts only when it has the manifest's SHA-256
--table      hand-written answers, instead of <catalog>/expect.tsv
--out        write the manifests with their block to this folder; without it they are written in place, and only when changed
--check      write nothing; a block that is missing or not what the sources give is a problem
--one-answer exit 1 too when a case has a lenient answer without its values, or `not_compared` hides an answer, or when a fixture's listing is not
             found. Without it they are only counted
--report     the lines `slug<TAB>case<TAB>field<TAB>why` of what could not be derived, and `answers` lines of --one-answer (stdout with --verbose)

expect.tsv has the columns fixture, case, key, value, why (tab separated, with that header). It overrides one derived key of one entry; `*` as
the fixture means every fixture built for the case. value is JSON, or plain text; `-` removes the key. The block is generated, so a
correction belongs in this table and not in the manifest. `lenient` is a list of changes of the listing ([]: as it is).
`also` is a list of further right answers beside `result`, each a list of such changes: a reader may give the listing with one of them, whole.
A change {"path", "optional": true} in `right` or `lenient`: a reader may leave the object out; one that lists it has to have it right.
Three keys are about the disk, also where it only contains the case (then the fixture is named): `open`, the right word, where Linux opens or refuses
it wrongly; `right`, a list of corrections of the listing; `not_compared`, a list of {path, field} that nothing defines (its `*` is every fixture that
contains the case).

not-compared.tsv has the columns field, where (volume, object, a path such as / or a type: file, dir, symlink), why: the fields of the listing that say something about the running Linux
and not about the disk, or that the format does not store there. The block names them as `not_compared`. A fourth column, `when`, limits a row to the disks
whose volume record in the view has a value: `<key>=<value>|<value>`.

Prints two lines: fixtures, entries, blocks changed, fields not derived; and the entries without one definitive answer. Exit 0; 1 with --check
when a block differs; 2 when it could not run, also for a program that is not installed. Python 3.9+, standard library only (.zst files as seekzstd.py reads them)."""
import argparse
import collections
import datetime
import hashlib
import importlib.util
import itertools
import json
import re
import shutil
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import casebook  # noqa: E402
import fixturelib as fl  # noqa: E402

FORMS = ("value", "absent", "optional", "line")   # what a correction or a change says of its path: one of these
UNPROVEN = ("no-reader", "judged", "refuses", "gate", "nothing-differs", "no-sibling", "choice", "not-in-view", "empty-answer")
KEYS = ("id", "class", "paths", "volume", "boot", "holds", "edit", "form", "result", "lenient", "also", "may_refuse", "basis", "fails", "still_reads", "limit", "mistake", "proven", "unproven")   # in this order
BASES = (*casebook.BASES, "single")   # what the answer rests on (conventions.md section 5, the order of truth); `single`, one program alone, is a gap like no basis
WHOLE = ("open", "right", "not_compared")   # keys of expect.tsv that go to the block and not to an entry
OPERATIONS = ("lstat", "open", "read", "seek", "readdir", "readlink", "getxattr", "listxattr")   # an `errors` key counts by its name up to a `:`
MANY = 10          # more failing objects than this are named by a folder that holds them all
LONGEST_EDIT = 600
HASHABLE = 1 << 32   # the longest file whose right content an adapter works out


class NoTool(Exception):
    """A program that reads the disk is not installed, so what the block has to be is not known."""


def unpacked(stored, dest):
    """fl.unpack_image; a missing program is no property of the image."""
    try:
        return fl.unpack_image(stored, dest)
    except FileNotFoundError:
        if shutil.which("qemu-img"):
            raise
        raise NoTool(f"qemu-img is not installed here, and {Path(stored).name} has to be read: nothing was compared or written for it. Run this in WSL")


# ---- the listing ---------------------------------------------------------------------------------------------------------------

def failed(errors):
    """The operations of a view line's `errors` that a test compares: no ioctl, no ENOTSUP (the driver does not have the operation), and
    no E2BIG or ERANGE of an attribute (`limited`). An ENOTSUP of a listed POSIX ACL name counts: the driver has the operation and refuses
    what it cannot decode (linux fs/posix_acl.c, a version other than 2)."""
    return {op: e for op, e in (errors or {}).items() if op.split(":")[0] in OPERATIONS
            and (e not in ("ENOTSUP", "EOPNOTSUPP") or op.startswith("getxattr:system.posix_acl_"))
            and not ("xattr" in op.split(":")[0] and e in ("E2BIG", "ERANGE"))}


def limited(line):
    """Whether an attribute's list or name is longer than the system call takes. A sound disk can have that; a break can cause it."""
    return any("xattr" in op.split(":")[0] and e in ("E2BIG", "ERANGE") for op, e in (line.get("errors") or {}).items())


def unread(line):
    """Whether Linux shows an object that has content and says neither what it is nor that it fails (a snapshot that is skipped in the
    activation, a volume too large to read). Nothing is known about reading it."""
    return line.get("type") in ("file", "blockdev") and "content" in line and line["content"] is None and not fails(line)


def fails(line):
    """Whether reading the line's object is an error."""
    return bool(failed(line.get("errors"))) or not_activated(line)


def shut(line):
    """Whether a folder could not be opened or listed, so that nobody knows what it holds; a failed attribute does not hide the content."""
    return any("xattr" not in op.split(":")[0] for op in failed(line.get("errors")))


def covers(path, below):
    """Whether the entry path stands for the listing path: the object itself, or anything below it."""
    return path == below or path == "/" or below.startswith(path + "/")


class Listing:
    """What the block needs of the view: how opening ended, and per path a hash of its lines and whether it fails. keep: its lines too, for an
    adapter that compares them (`values`)."""

    def __init__(self, chunks, keep=False):
        self.head, self.lines, self.more, self.fails, self.limited, self.unread = None, {}, collections.Counter(), set(), set(), set()
        self.unsure = {}   # {path: line} of the objects in the last three
        self.boots = set()   # the numbers of the boot lines
        self.ranges, self.lost = 0, 0   # of a container's disk: the ranges that the view has, and those of them that fail
        self.values = {}
        for raw in split_lines(chunks):
            line = json.loads(raw)
            if self.head is None:
                self.head = record(line)
                continue
            path = line.get("path")
            if path is None:
                if "boot" in line:
                    self.boots.add(line["boot"])
                self.ranges += "range" in line
                self.lost += "range" in line and fails(line)
                continue
            if path in self.lines:
                self.more[path] += 1
            if keep:
                self.values[path] = line
            self.lines[path] = hash((self.lines.get(path), raw))   # compared within one run only
            if fails(line):
                self.fails.add(path)
            elif limited(line):
                self.limited.add(path)
            elif unread(line) and (line["type"] == "file" or "public" in (line.get("lvm:lv_role") or [])) and not line.get("lvm:lv_skip_activation"):
                self.unread.add(path)
            if path in self.fails or path in self.limited or path in self.unread:
                self.unsure[path] = line
        self.head = self.head or {}
        # the volume's label could not be read: the error of ioctl FS_IOC_GETFSLABEL under `<fs>:label_error` (vmjob.py), a fault of the volume
        self.label_error = next((v for k, v in self.head.items() if k.endswith(":label_error") and v), None)

    @property
    def opens(self):
        return self.head.get("state") not in fl.UNOPENED and (bool(self.lines or self.ranges) or self.head.get("partitions:table") is not None)   # a table may have no partition

    def times(self, path):
        """How many lines the path has."""
        return (path in self.lines) + self.more[path]

    def below(self, path):
        return {p: h for p, h in self.lines.items() if covers(path, p)}


def record(line):
    """The volume or disk record in a view's first line."""
    return line.get("volume") or line.get("disk") or line


def not_activated(line):
    """An LV that a user sees and that the driver has no device for: reading it is an error."""
    return ("lvm:lv_active" in line and line["lvm:lv_active"] is None and line.get("content") is None and not line.get("lvm:lv_skip_activation")
            and "public" in (line.get("lvm:lv_role") or []))


def split_lines(chunks):
    """The text lines of byte chunks, split at \\n alone (a name may hold U+2028)."""
    rest = b""
    for chunk in chunks:
        *whole, rest = (rest + chunk).split(b"\n")
        yield from (x.decode("utf-8") for x in whole if x.strip())
    if rest.strip():
        yield rest.decode("utf-8")


# ---- the catalog's tables ------------------------------------------------------------------------------------------------------

def table(path, header=None):
    """The rows of a tab separated table as dicts; [] when there is none. Quotes are plain characters. A file without the header
    line it has to hold (empty, or comments only) is an error."""
    if not Path(path).is_file():
        return []
    rows = [r.split("\t") for r in Path(path).read_text(encoding="utf-8").split("\n") if r.strip() and not r.startswith("# ")]
    if not header and not rows:
        raise fl.Fatal(f"{path}: the table is empty, not even a header line: write it again (checklist.tsv: checklist.py build)")
    header = header or rows.pop(0)
    return [dict(zip(header, r + [""] * (len(header) - len(r)))) for r in rows]


def broken_image(case):
    """Whether the case's image is a broken one (its class)."""
    return casebook.class_of(case) not in (None, "VAL")


def reader_name(fs):
    """The reference reader's name of catalog `fs` as texts say it: its plug-in's REFERENCE_READER, "Linux" without a plug-in."""
    sys.path.append(str(Path(__file__).resolve().parents[1] / "phase2"))
    import formats
    try:
        name = formats.load(fs).REFERENCE_READER
    except formats.Fatal:
        return "Linux"
    return "Linux" if name == "linux" else name


class Catalog:
    """What every format has. A format with proofs has a subclass, whose proof(slug, case, design, shows) gives True, or a word of UNPROVEN."""
    fs = None
    keeps_lines = False      # whether of_disk() needs the listing's lines
    proof_of_right = False   # whether the wrong readers were compared with the right answer: a correction or a lenient answer then takes nothing from the proof

    def __init__(self, folder, hand=None):
        self.folder = Path(folder)
        self.rules = {r["id"]: r.get("rule", "") for r in table(self.folder / "tally-rules.tsv")}
        self.checklist = {r["id"]: r for r in table(self.folder / "checklist.tsv")}
        self.cases = casebook.cases(self.folder)
        self.names = casebook.names(self.folder)
        self.not_compared = [(r.get("when") or "", skipped(r)) for r in table(self.folder / "not-compared.tsv")]
        self.hand = collections.defaultdict(list)
        for r in table(hand or self.folder / "expect.tsv"):
            self.hand[r["fixture"], r["case"]].append((r["key"], r["value"]))
        self.reader_name = reader_name(self.folder.name)   # as the texts say it
        self.differs_file = "reader-differs" if (self.folder / "reader-differs.tsv").is_file() else "linux-differs"
        self.went = went_into(self.names, table(self.folder / "candidates.tsv"), self.cases)
        self.load()

    def load(self):
        pass

    def of_disk(self, slug, images, aimed, view, folders):
        """({(slug, case): [(key, value)]} as rows of expect.tsv that the format's own reading of the disk gives, [(case, field, why)] of what it
        could not give). images: the manifest's. folders: {case: its folders on the disk}. A row of expect.tsv stands above such a row."""
        return {}, []

    def tsv(self, name, *keys):
        """{key columns: [rows]} of one of the catalog's tables."""
        out = collections.defaultdict(list)
        for r in table(self.folder / f"{name}.tsv"):
            out[tuple(r[k] for k in keys) if len(keys) > 1 else r[keys[0]]].append(r)
        return out

    def expected(self, case):
        """The record's `expected`, {} without one."""
        return (self.cases.get(case) or {}).get("expected") or {}

    def edit(self, slug, case, design, readme):
        """The exact edit that broke the image, or None."""
        said = self.edit_said(case, design, readme)
        return said if said and "py:" not in said else self.edit_recorded(case) or said   # a program's name is no edit

    def edit_recorded(self, case):
        """The field edits of the record's first route that has any, in words, or None."""
        edits = next((b["edits"] for b in (self.cases.get(case) or {}).get("build") or [] if b.get("edits")), [])
        return one_line("; ".join(f"{e['structure']}: {e['field']} = {e['value']}" for e in edits)) or None

    def edit_said(self, case, design, readme):
        """The edit as the readme, the design's purpose or its host steps have it, or None."""
        m = re.search(r"^The break: (.+?)(?=\n\s*\n|\Z)", readme or "", re.M | re.S)
        if m:
            return one_line(m[1])
        purpose = design.get("purpose") or ""
        m = re.match(rf"Break of {case}(?: \(.*?\))?: ", purpose, re.S)
        if m:
            return one_line(purpose[m.end():])
        steps = [s["argv"] for s in design.get("steps") or [] if case in (s.get("case") or []) and s.get("where") == "host"]
        said = "; ".join(" ".join(a for a in argv[1:] if a not in ("$IMG", "--", "mark")) for argv in steps if argv[1:] != ["$IMG", "mark"])
        if ".debugfs" in said and purpose:   # a script's name is no edit: the design says in words what it does
            return one_line(re.sub(rf"^Break of {case}\b[,:]? *", "", purpose))
        return one_line(said) or None

    def proof(self, slug, case, design, shows):
        return "no-reader"

    def against_none(self, slug, case):
        """The (path, field) of its proofs, when each is a value where the disk has none: a test sees them only where an answer names the field. [] else."""
        return []

    def strict(self, slug, case, shows):
        """Whether the mistake is that the reader refuses."""
        return bool(re.match(r"(refuses|rejects)\b", shows))

    def refused_twice(self, slug, case):
        """Whether the catalog says that two outside readers refuse this break and that this refusal is its proof. It proves the case
        only where its answer is `refuses` (NOTE-12 ruling 10); for any other answer the case keeps the word that proof() gave."""
        return False


CASE_NAME = r"[A-Z0-9]+(?:-[A-Z0-9]+)*-\d{3}"


def went_into(names, candidates, cases):
    """{name: (case of today or None, why)} of every name that is not a case of today: the case it went into, following names.tsv's `new`,
    a removed candidate's `into` (its `old` may hold several names, `<ID>#<n>` too) and a names.tsv reason `went into <ID>` or `merged into
    <ID>`, as far as a case of today; None where it was removed without one. A name that became several cases is not followed."""
    step, why = {}, {}
    for r in names:
        new = r.get("new", "")
        if new and new != "-":
            step.setdefault(r["old"], set()).add(new)
        elif new == "-":
            m = re.search(rf"\b(?:went|merged) into ({CASE_NAME})\b", r.get("reason", ""))
            step.setdefault(r["old"], set()).update([m[1]] if m else [])
        if r.get("old"):
            why.setdefault(r["old"], one_line(r.get("reason", "")))
    for r in candidates:
        if r.get("state") != "removed":
            continue
        for old in re.findall(CASE_NAME, r.get("old", "")):
            if old not in cases:
                step.setdefault(old, set()).update(re.findall(CASE_NAME, r.get("into", ""))[:1])
                why[old] = one_line(r.get("reason", "")) or why.get(old, "")
    out = {}
    for name in step:
        at, seen = name, set()
        while at not in cases and at not in seen and len(step.get(at, ())) == 1:
            seen.add(at)
            at = next(iter(step[at]))
        if at in cases:
            out[name] = (at, why.get(name, ""))
        elif not step.get(at) and at not in cases:
            out[name] = (None, why.get(name, ""))
    return out


def merged_rows(went, names):
    """names.tsv rows that give a case the folders of every name that went into it through a merge or a removal, also over several steps
    (casebook.folders follows one); the plain renamings are names.tsv's own."""
    direct = {(r["old"], r["new"]) for r in names}
    return [{"old": old, "number": "", "new": case, "old_image": "", "new_image": "", "reason": "merged: " + why}
            for old, (case, why) in sorted(went.items()) if case and (old, case) not in direct]


def no_case(build, view, catalog, folders, aimed):
    """[{"path", "was"}] of the case folders on the disk that no entry of the block has and whose name leads to no case of today (went_into):
    a removed case, or a name that no table knows. A folder of a case of today, or of one that went into it, that the disk only contains is
    no such object: that case has it."""
    claimed = {f for c in aimed for f in folders[c]}
    names = {n for r in catalog.names for n in (r["old"], r["new"]) if n and n != "-"} | set(catalog.went) | set(catalog.cases)
    formats = fl._formats()
    try:
        fmt = formats.load(build.get("catalog") or formats.fs_of(build.get("fixture") or ""))
        as_stored = lambda n, mtype=fl.log_mount(build)[1]: fmt.case_folder(n, mtype or fmt.MOUNT_TYPE)  # noqa: E731
    except formats.Fatal:   # a catalog without a plug-in keeps the plain names (fl.case_folder)
        as_stored = lambda n: n  # noqa: E731
    stored = {}
    for n in sorted(names):
        stored.setdefault(f"/cases/{as_stored(n)}", n)
    out = []
    for path in sorted(p for p in view.lines if p.count("/") == 2 and p.startswith("/cases/") and p not in claimed):
        name = stored.get(path, path.split("/")[2])
        if name in catalog.cases or (catalog.went.get(name) or (None,))[0]:
            continue   # a case of today has it, here or on its own disk
        if name not in catalog.went and not re.fullmatch(CASE_NAME, name):
            continue   # a folder that no case name made
        out.append({"path": path, "was": name})
    return out


def holds_when(when, head):
    """Whether a row of not-compared.tsv is about this disk: `<volume key>=<value>|<value>`, or empty for every disk."""
    key, _, values = when.partition("=")
    return not when or str(head.get(key)) in values.split("|")


def skipped(row):
    """A row of not-compared.tsv in the block's form: a field everywhere, of one object (`where` is its path) or of one type of object."""
    where = row.get("where", "")
    return {"path": where, "field": row["field"]} if where.startswith("/") else {"field": row["field"], "type": where} if where in ("file", "dir", "symlink") else row["field"]


def one_line(text):
    return " ".join(text.split())


KIND = (("other data", True), ("too strict", True), ("label", True), ("wrong size", True), ("judged", "judged"), ("choice", "choice"), ("gate", "gate"),
        ("driver refuses only", "gate"), ("linux refuses", "choice"), ("no sibling", "no-sibling"), ("nothing differs", "nothing-differs"),
        ("plain form", "nothing-differs"), ("right data", "nothing-differs"), ("not visible", "not-in-view"), ("refuses", "refuses"), ("silent", "empty-answer"),
        ("nothing there", "empty-answer"), ("does not end", "empty-answer"), ("implausible reader", "no-reader"), ("none", "no-reader"))


def of_kind(kind):
    """A proof kind of the catalogs' tables as True or a word of UNPROVEN; None for one that is not known."""
    return next((v for k, v in KIND if kind.strip().lower().startswith(k)), None) if kind.strip() else "no-reader"


NONE = {"label": "label", "guid": "uuid", "uuid": "uuid", "target": "target", "xattrs": "xattrs", "mtime": "mtime", "atime": "atime", "ctime": "ctime", "btime": "btime", "reparse": "ntfs:reparse"}
FOR_NONE = re.compile(r"(?:\(.*?\) )?(?:(volume):?|(/.*?):) (\w+):? .* for None|shows (volume) (\w+)")


def for_none(shows):
    """(path, field) where a wrong reader's difference is a value that the right reader does not give, else None. The listing has null there, which is not compared."""
    m = FOR_NONE.fullmatch(one_line(shows or ""))
    path, field = (m[1] or m[2] or m[4], NONE.get(m[3] or m[5])) if m else (None, None)
    return (path, field) if field else None


def best(found):
    """One answer for several mistakes of a case: proven when one of them is."""
    found = [f for f in found if f is not None]
    return True if True in found else found[0] if found else None


class Fat(Catalog):
    def load(self):
        self.plan = self.tsv("fixture-plan", "id", "image")

    def rows(self, slug, case):
        return self.plan.get((case, slug), [])

    def proof(self, slug, case, design, shows):
        found = []
        for r in self.rows(slug, case):
            if r["proof"] == "volume numbers":
                found.append("not-in-view" if all(m.startswith("dirty") for m in r["mistakes"].split()) else True)
            else:
                found.append(of_kind(r["proof"]))
        return best(found) if found else "no-reader"

    def against_none(self, slug, case):
        good = [r for r in self.rows(slug, case) if of_kind(r["proof"]) is True]
        return [("volume", "label")] if good and all(r["proof"] == "label" for r in good) else []   # Linux gives no label: it is in `right` or nowhere

    def strict(self, slug, case, shows):
        rows = self.rows(slug, case)
        return bool(rows) and all(r["proof"] == "too strict" for r in rows)


class Squashfs(Catalog):
    def load(self):
        self.shows, self.broken = self.tsv("case-shows", "case"), self.tsv("break-shows", "break")
        self.siblings = self.tsv("reader-siblings", "case", "reader")
        self.on_image = self.tsv("image-proofs", "fixture", "case")

    KINDS = {"other data": True, "refuses what Linux reads": True, "silent zeros": "empty-answer", "stops elsewhere": "no-sibling",
             "right data": "nothing-differs", "nothing": "nothing-differs"}

    def proof(self, slug, case, design, shows):
        """What the named readers gave on this very image (image-proofs.tsv); the word of the case where the table has no row"""
        said = self.of_case(case)
        seen = [(r["reader"], self.KINDS.get(r["verdict"])) for r in self.on_image.get((slug, case), []) if r["reader"] != "-"]
        if said in ("judged", "choice") or not seen:
            return said
        if not broken_image(case):
            seen = [(r, "no-sibling" if k is True and not self.sibling(case, r) else k) for r, k in seen]
        return best([k for _, k in sorted(seen, key=lambda x: x[1] == "nothing-differs")])

    TWICE = re.compile(r"^judged:.*\bthe proof is the refusal by two outside readers\b")

    def refused_twice(self, slug, case):
        """A break without a reader whose break-shows text says "judged: ... the proof is the refusal by two outside readers ..."."""
        r = (self.broken.get(case) or [{}])[0] if broken_image(case) else {}
        return not r.get("reader", "").strip() and bool(self.TWICE.match(one_line(r.get("shows", ""))))

    def sibling(self, case, reader):
        row = self.siblings.get((case, reader))
        return bool(row) and not row[0]["agrees with the right one on"].startswith("NO SIBLING")

    def of_case(self, case):
        if broken_image(case):
            r = (self.broken.get(case) or [{}])[0]
            return True if r.get("reader") else "judged" if r.get("shows", "judged").startswith("judged") else "no-reader"
        r = (self.shows.get(case) or [{}])[0]
        if not r.get("reader"):
            kind, shows = r.get("no-reader", ""), r.get("shows", "")
            if kind == "right data" and "is right too" in shows:
                return "choice"
            return "no-reader" if kind == "plain form" and re.search(r"\breads (none|no)\b", shows) else of_kind(kind)
        return True if any(self.sibling(case, x) for x in r["reader"].split(",")) else "no-sibling"


class Lvm(Catalog):
    def load(self):
        self.forms = self.tsv("break-forms", "slug")

    def proof(self, slug, case, design, shows):
        for r in self.forms.get(slug, []):
            return of_kind(r["proof"])
        return True if (design.get("wrong") or {}).get(case) else "no-reader"   # `unchecked` is a reader too, without the check that the image needs

    def edit(self, slug, case, design, readme):
        said = super().edit(slug, case, design, readme)
        return said and re.sub(r"^(\$IMG\d*\s+)+(-- )?", "", said)   # the disk files of the edit's command


class Xfs(Catalog):
    READERS = ("without it", "without the structure's", "without any", "other ways")

    def load(self):
        self.kinds = self.tsv("proof-kinds", "image", "case")
        self.table = {k: r[0] for k, r in self.tsv("break-table", "break").items()}

    def strict(self, slug, case, shows):
        return self.table.get(case, {}).get("verdict") == "too strict" or super().strict(slug, case, shows)

    def proof(self, slug, case, design, shows):
        if not broken_image(case):
            rows = self.kinds.get((slug, case))
            return best([of_kind(r["kind"]) for r in rows]) if rows else "no-reader"
        if "Which way a reader goes" in shows:
            return "choice"
        if "reads behind the end of the block" in shows:
            return "gate"
        if "all zeros" in shows:
            return "empty-answer"
        if "without an end" in shows:
            return "empty-answer"
        if shows.startswith(("[without", "One that checks nothing")):
            return True
        row = self.table.get(case, {})   # a line in a person's words: what the readers did is in the table
        if "goes wrong a step later" in shows or row.get("verdict") == "gate":
            return "gate"
        if shows.lower().startswith("nothing differs"):
            return "nothing-differs"
        # "log" is measured against the sound volume, so it says nothing where Linux reads on and gives such an answer itself
        did = " | ".join(row.get(c, "") for c in (*self.READERS, *(["log"] if row.get("Linux", "").startswith("refuses") else [])))
        if row.get("verdict") == "too strict" or "other data: " in did:
            return True
        if "loop: " in did:
            return "empty-answer"
        return "gate" if row.get("without it", "").startswith("gate: ") and "crash: " not in did and "zeros: " not in did else "judged"


class ByKinds(Catalog):
    """A catalog whose wrong readers write proof-kinds.tsv with the columns image, case, mistake, kind, shows, for the broken images and the valid ones alike."""

    def load(self):
        self.kinds = self.tsv("proof-kinds", "image", "case")

    def proof(self, slug, case, design, shows):
        rows = self.kinds.get((slug, case))
        return best([of_kind(r["kind"]) for r in rows]) if rows else "no-reader"

    def against_none(self, slug, case):
        found = [for_none(r["shows"]) for r in self.kinds.get((slug, case), []) if of_kind(r["kind"]) is True]
        return found if all(found) else []

    def strict(self, slug, case, shows):
        rows = self.kinds.get((slug, case))
        return bool(rows) and all(r["kind"] == "too strict" for r in rows)


class Btrfs(ByKinds):
    """Where linux-differs.tsv says that Linux is wrong, expect.tsv has the right answer. corpus-btrfs's wrongreaders.py judges each wrong reader
    with the guide's code, against every right answer of the case."""
    fs = "btrfs"
    proof_of_right = True


class Iso9660(ByKinds):
    """Where linux-differs.tsv says that Linux is wrong, expect.tsv has the right answer. A fault of the boot catalog is no fault of the listing:
    a row of expect.tsv says it with the key `boot`."""
    fs = "iso9660"


class Udf(ByKinds):
    """Linux is the reference reader; where it departs from the right answer, expect.tsv has the right one. corpus-udf's proofs.py runs the
    wrong readers on the stored image and compares them with every right answer of the manifest."""
    fs = "udf"
    proof_of_right = True

    def strict(self, slug, case, shows):
        return False                                           # a refusal that is a right answer has the kind `choice` already


class Ext4(Udf):
    """As UDF: corpus-ext4's proofs.py runs the wrong readers on the stored image. Where such a reader gives nothing but errors, the kind is `refuses`."""
    fs = "ext4"


class Ntfs(ByKinds):
    """Server 2025 is the reference reader; where it departs from the right answer, expect.tsv has the right one. corpus-ntfs's wrongreaders.py
    compares the wrong readers with that right answer."""
    fs = "ntfs"
    proof_of_right = True


class Refs(ByKinds):
    """The listing is Server 2025's, which confirm.py of corpus-refs compares with what was written; its mistakes.py runs the wrong readers
    and gives `choice` to one whose answer is the lenient one."""
    fs = "refs"
    proof_of_right = True


class Zfs(ByKinds):
    """The listing is OpenZFS's, from a fresh import of the stored pool; the set's wrong readers are compared with every right answer of the case."""
    fs = "zfs"
    proof_of_right = True


class ReiserFs(ByKinds):
    """The listing is that of the kernel named in the manifest; where it departs from the right answer, expect.tsv has the right one. The set's
    wrong readers are compared with every right answer of the case."""
    fs = "reiser3"
    proof_of_right = True


class Vhd(ByKinds):
    """The listing is what was written, and mistakes.py of corpus-vhd compares the wrong readers with it and with the second answer of a case."""
    fs = "vhd"
    proof_of_right = True


class Vhdx(Vhd):
    fs = "vhdx"


class Vmdk(ByKinds):
    """The listing is what was written, and mistakes.py of corpus-vmdk compares the wrong readers with it and with the second answer of a case."""
    fs = "vmdk"
    proof_of_right = True


class Exfat(ByKinds):
    """Where linux-differs.tsv says that the catalog's right reader (corpus-exfat's exfatread.py) is right and Linux is not, the block gets what
    that reader says: of the stored image, the manifest's, the values that the table's row is about."""
    fs = "exfat"
    FIELDS = {"size": "size", "data": "content", "kind": "type", "attributes": "exfat:attributes", "mtime": "mtime", "atime": "atime", "btime": "btime",
              "fails": "errors", "other case": "exfat:other_case_opens"}
    VOLUME = {"label": "label", "free": "exfat:statfs_bfree", "cluster_size": "exfat:statfs_bsize", "clusters": "exfat:statfs_blocks"}
    ATTRS = ((1, "ro"), (2, "hidden"), (4, "sys"), (8, "volume"), (16, "dir"), (32, "arch"))   # the names of the view's key exfat:attributes

    def load(self):
        super().load()
        self.differs = self.tsv(self.differs_file, "image")

    def reader(self):
        """The module exfatread.py of the catalog's checkout; None where it has none."""
        file = self.folder.resolve().parents[1] / ".claude" / "skills" / "corpus-exfat" / "scripts" / "exfatread.py"
        if not file.is_file():
            return None
        spec = importlib.util.spec_from_file_location("exfatread", file)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module

    def of_disk(self, slug, images, aimed, view, folders):
        said = [r["difference"] for r in self.differs.get(slug, []) if r.get("right") == "the reader"]
        if not said or not aimed:
            return {}, []
        lacks = lambda why: ({}, [("-", "right", one_line(why))])  # noqa: E731
        ex = self.reader()
        if ex is None:
            return lacks(f"{self.differs_file}.tsv has the right reader right, and there is no exfatread.py")
        if not images:
            return lacks("the manifest names no image")
        image = images[0]
        stored = fl.image_dir(self.fs) / image["file"]
        with tempfile.TemporaryDirectory(prefix="expect-") as work:
            try:
                if not fl.is_kept(stored) or fl.sha256_file(stored) != image["sha256"]:
                    return lacks(f"the image store has no {image['file']} with the manifest's SHA-256")
                raw = unpacked(stored, Path(work) / "raw")
                vol = ex.Vol(str(raw))
                try:
                    return self.rows(slug, folders, view, ex, ex.Reader(vol), said)
                finally:
                    del vol   # it holds the file open
            except (OSError, LookupError, ValueError, struct.error, subprocess.CalledProcessError, fl.Fatal, ex.Fault) as e:
                return lacks(f"the right reader did not read the image: {type(e).__name__}: {e}")

    def rows(self, slug, folders, view, ex, r, said):
        aimed = list(folders)
        rows, right, lacks = collections.defaultdict(list), [], []
        every = lambda key, value: [rows[slug, case].append((key, value)) for case in aimed]  # noqa: E731
        for text in said:
            if text.startswith("mount: "):
                if text.startswith("mount: Linux mounts") and r.why and view.opens:
                    every("open", "refuses"), every("result", "refuses"), every("volume", "true")
                elif text.startswith("mount: Linux refuses") and not r.why and not view.opens:
                    every("open", "unlisted"), every("result", "reads-as-valid"), every("volume", "true")
                    right += self.listing(ex, r)
                else:
                    lacks.append(("-", "right", one_line(f"{self.differs_file}.tsv is behind the view or the reader: {text}")))
                continue
            found = self.about(ex, r, view, text) if not r.why else None
            if found is None:
                lacks.append(("-", "right", one_line(f"a difference that the adapter cannot turn into a correction: {text}")))
            else:
                right += found
        by_case = collections.defaultdict(list)
        for x in right:
            case = next((c for c in aimed if any(covers(f, x["path"]) for f in folders[c])), aimed[0])
            if x not in by_case[case]:
                by_case[case].append(x)
        for case, found in by_case.items():
            rows[slug, case].append(("right", json.dumps(found, ensure_ascii=False)))
        return dict(rows), lacks

    def about(self, ex, r, view, text):
        """The corrections for one row's difference, as against-linux.py prints it; [] when it corrects nothing, None when it is not understood.
        A `*` in the row stands for any text, as there: in the path it takes every object that matches, for a field every field of the line."""
        if text.startswith("*: before the edits "):   # a remark on the reader against the unedited volume, not on Linux
            return []
        m = re.match(r"(free|label|cluster_size|clusters): ", text)
        if m:
            value = {"free": r.free, "label": None if isinstance(r.label, ex.Fault) else plain(r.label), "cluster_size": r.v.cluster,
                     "clusters": r.v.boot.count}[m[1]]
            return [{"path": "volume", "field": self.VOLUME[m[1]], "value": value}]
        shows = re.match(r"(/.*): Linux shows (\d+), the reader (\d+)$", text)
        field = not shows and (re.match(r"(/.*) (size|data|kind|attributes|mtime|atime|btime|fails|other case): ", text) or re.match(r"(/.*) (\*)$", text))
        if not shows and not field:
            return None
        pattern = re.compile(".*".join(map(re.escape, (shows or field)[1].split("*"))))
        mine = collections.defaultdict(list)
        for p, s, fault in r.walk():
            if pattern.fullmatch(plain(p)):
                mine[plain(p)].append((s, fault))
        out = []
        if shows:
            path, theirs, ours = shows[1], int(shows[2]), int(shows[3])
            if not ours and "*" not in path and view.times(path) == theirs:
                return [{"path": path, "absent": True, **({"nth": n} if theirs > 1 else {})} for n in range(1, theirs + 1)]
            if theirs or not mine or any(len(found) != ours or view.times(p) for p, found in mine.items()):
                return None
            return [{"path": p, "line": self.line(ex, r, s, fault), **({"nth": n} if ours > 1 else {})}
                    for p, found in mine.items() for n, (s, fault) in enumerate(found, 1)]
        what = field[2]
        fields = ("errors", "type", "size", "content", "exfat:attributes", "mtime", "atime", "btime") if what == "*" else \
            ("errors", "size", "content") if what == "fails" else (self.FIELDS[what],)   # what an error took goes with it
        if not mine or any(view.times(p) != len(found) for p, found in mine.items()):
            return None
        for path, found in mine.items():
            for n, (s, fault) in enumerate(found, 1):
                line = self.line(ex, r, s, fault)
                if what == "other case":
                    line["exfat:other_case_opens"] = turned(ex, r, s)
                out += [{"path": path, "field": k, "value": line.get(k), **({"nth": n} if len(found) > 1 else {})} for k in fields]
        return out

    def line(self, ex, r, s, fault):
        """A listing's line of one object as the right reader has it, without its path."""
        line = {"type": "dir" if s.is_dir else "file", "size": r.size(s), "exfat:attributes": [n for b, n in self.ATTRS if s.attr & b]}
        line.update({k: view_time(t) for k, t in r.times(s).items()})
        try:
            if fault:
                raise fault
            if not s.is_dir:
                if line["size"] > HASHABLE:   # the zeros behind the valid length are hashed one by one
                    raise ValueError(f"a file of {line['size']} bytes is too long to hash")
                h = hashlib.sha256()
                for off, length in r.pieces(s):
                    for at in range(0, length, 1 << 20):
                        n = min(1 << 20, length - at)
                        h.update(bytes(n) if off is None else r.v.at(off + at, n))
                line["content"] = {"sha256": h.hexdigest(), "holes": []}
        except ex.Fault:
            line["errors"] = {"read": "EIO"}
        return line

    def listing(self, ex, r):
        """The corrections that are the whole listing, for a volume that Linux does not open."""
        out = [{"path": "volume", "field": f, "value": v} for f, v in
               (("label", None if isinstance(r.label, ex.Fault) else r.label and plain(r.label)), ("exfat:statfs_bsize", r.v.cluster),
                ("exfat:statfs_blocks", r.v.boot.count), ("exfat:statfs_bfree", r.free)) if v is not None]
        out.append({"path": "/", "line": {"type": "dir"}})
        seen = collections.Counter()
        for p, s, fault in r.walk():
            path = plain(p)
            seen[path] += 1
            out.append({"path": path, "line": self.line(ex, r, s, fault), **({"nth": seen[path]} if seen[path] > 1 else {})})
        return out


def plain(s):
    """A name of the right reader as a view's `path` shows it."""
    return s and s.encode("utf-8", "replace").decode("utf-8")


def view_time(ns):
    sec, nsec = divmod(ns, 10 ** 9)
    return fl.iso_time(sec, nsec)


def turned(ex, r, s):
    """What opens by the object's name with the case of its letters turned round, as the key exfat:other_case_opens says it."""
    name = ex.text(s.listed)
    other = "".join(c.swapcase() if len(c.swapcase()) == 1 and (ord(c) > 0xFFFF) == (ord(c.swapcase()) > 0xFFFF) else c for c in name)
    if other == name:
        return None
    hit = r.lookup(s.folder, other)
    return "ENOENT" if hit is None else "itself" if hit is s else "another"


class Partitions(ByKinds):
    """A disk's design has the right list of partitions, as the build wrote it: every difference of Linux's listing from it is a correction. linux-differs.tsv
    says why Linux differs; a difference without a row, or a row without one, is reported. A value that Linux does not say needs no row.
    The status word of an Apple map is in the answers of the cases whose tally rule names it; no reader of the listing shows it."""
    fs = "partitions"
    keeps_lines, proof_of_right = True, True   # its wrong readers are compared with the design's list, and not with Linux's
    FIELDS = {"start": "partitions:start", "length": "size", "type": "partitions:type", "partitions:name": "partitions:name", "partitions:id": "partitions:id",
              "partitions:flags": "partitions:flags"}

    def load(self):
        super().load()
        self.differs = self.tsv(self.differs_file, "image")

    def of_disk(self, slug, images, aimed, view, folders):
        file = self.folder / "designs" / f"{slug}.json"
        if not aimed or not file.is_file():
            return {}, []
        design = fl.load_json(file)
        listing, hand = design.get("listing") or {}, [r for case in aimed for r in self.hand.get((slug, case), [])]
        if not listing or not images:
            return {}, []
        table, apple = design["table"], design["table"] == "apm" and not any("status" in self.rules.get(c, "") for c in aimed)
        lacks, fixes, plain, leave = [], [], [], []   # plain: what Linux does not say; leave: what is not compared
        for field, value in (("partitions:table", table), ("uuid", design.get("disk_id"))):
            has = view.head.get(field) or None
            if has != value:
                (plain if has is None and view.opens else fixes).append({"path": "volume", "field": field, "value": value})
        raw = Raw(self.fs, images[0])
        try:
            for path in sorted({*listing, *view.values}, key=lambda p: int(p[1:])):
                want, has = listing.get(path), view.values.get(path)
                if want is None:
                    also = (design.get("also_right") or {}).get(path)   # the other answer that a lenient reader may give
                    if not also or (also["start"], also["length"]) != (has.get("partitions:start"), has.get("size")):
                        fixes.append({"path": path, "absent": True})
                    elif not any(k == "lenient" and path in optional(json.loads(v)) for k, v in hand):
                        lacks.append(("-", "lenient", f"{path}: the design lets a reader list it or not, and no row of expect.tsv marks it `optional`"))
                    continue
                line = {vk: want.get(k) for k, vk in self.FIELDS.items()}
                if apple:
                    line["partitions:flags"] = None
                if has is None:
                    right = self.content(raw, want)
                    fixes.append({"path": path, "line": {"type": "file", "content": right, "errors": None, **line}})
                    leave += [{"path": path, "field": k} for k, v in (("size", line["size"]), ("content", right)) if v is None]
                    continue
                for field, value in line.items():
                    if value is None and (field == "size" or table == "mbr" and has.get(field) is not None):   # an MBR has no ID or name: a program makes them up
                        leave.append({"path": path, "field": field})
                    elif has.get(field) != value and value is not None:
                        (plain if has.get(field) is None else fixes).append({"path": path, "field": field, "value": value})
                    elif value is None and has.get(field) is not None and not any(k == "not_compared" and f'"{field}"' in v for k, v in hand):
                        lacks.append(("-", "right", f"{path}: {self.reader_name} gives {field}, and neither the design nor `not_compared` says anything of it"))
                if (has.get("partitions:start"), has.get("size")) != (want["start"], want.get("length")):
                    right = self.content(raw, want)
                    (fixes if right else leave).append({"path": path, "field": "content", **({"value": right} if right else {})})
        except (OSError, LookupError, ValueError, struct.error, subprocess.CalledProcessError, fl.Fatal) as e:
            return {}, [("-", "right", one_line(f"the image was not read: {type(e).__name__}: {e}"))]
        finally:
            raw.close()
        if bool(fixes) != bool(self.differs.get(slug)):
            lacks.append(("-", "right", f"{self.reader_name}'s list is not the design's, and {self.differs_file}.tsv has no row" if fixes else f"{self.differs_file}.tsv has a row, and {self.reader_name}'s list is the design's"))
        written, fixes = bool(fixes), fixes + plain
        rows, first = collections.defaultdict(list), next((c for c in aimed if broken_image(c)), aimed[0])
        if not view.opens:
            strict = any(k == "result" and v == "refuses" for k, v in hand)   # then a lenient reader alone has the list
            for case in aimed:
                rows[slug, case] += [] if strict else [("open", "ok"), ("result", "reads-as-valid"), ("volume", "true")]
            rows[slug, first].append(("lenient" if strict else "right", json.dumps(fixes, ensure_ascii=False)))
        elif fixes:
            rows[slug, first].append(("right", json.dumps(fixes, ensure_ascii=False)))
        if leave:
            rows[slug, first].append(("not_compared", json.dumps(leave)))
        for case in aimed if written else ():   # what Linux shows is not what the answer rests on
            rows[slug, case].append(("basis", "written"))
        return dict(rows), lacks

    @staticmethod
    def content(raw, want):
        """The hash of the partition's bytes; None where they are too many, or not all on the disk."""
        size = want.get("length")
        digest = raw.digest(want["start"], size) if size and size <= HASHABLE else None
        return digest and {"sha256": digest, "holes": []}


class Raw:
    """The raw disk of a manifest's image, unpacked when it is first read."""

    def __init__(self, fs, image):
        self.stored, self.image, self.work, self.file = fl.image_dir(fs) / image["file"], image, None, None

    def digest(self, at, size):
        """The SHA-256 of these bytes, or None when the disk ends before them."""
        if self.file is None:
            if not fl.is_kept(self.stored) or fl.sha256_file(self.stored) != self.image["sha256"]:
                raise LookupError(f"the image store has no {self.image['file']} with the manifest's SHA-256")
            self.work = tempfile.TemporaryDirectory(prefix="expect-")
            self.file = open(unpacked(self.stored, Path(self.work.name) / "raw"), "rb")  # noqa: SIM115
        self.file.seek(at)
        digest = hashlib.sha256()
        while size:
            part = self.file.read(min(size, 1 << 20))
            if not part:
                return None
            digest.update(part)
            size -= len(part)
        return digest.hexdigest()

    def close(self):
        if self.file is not None:
            self.file.close()
        if self.work is not None:
            self.work.cleanup()


ADAPTERS = {"fat": Fat, "squashfs": Squashfs, "udf": Udf, "lvm": Lvm, "xfs": Xfs, "exfat": Exfat, "btrfs": Btrfs, "iso9660": Iso9660, "partitions": Partitions, "ntfs": Ntfs, "refs": Refs, "zfs": Zfs, "reiser3": ReiserFs, "ext4": Ext4, "vhd": Vhd, "vhdx": Vhdx, "vmdk": Vmdk}


def open_catalog(folder, hand=None):
    return ADAPTERS.get(Path(folder).name, Catalog)(folder, hand)


# ---- deriving ------------------------------------------------------------------------------------------------------------------

def top_paths(paths):
    """The paths without those below another; one folder that holds them all when they are many (None: the root)."""
    top = {}
    for p in sorted(paths):   # a folder comes before what is in it
        if p not in top and "/" not in top and not any(p[:m.start()] in top for m in re.finditer("/", p)):
            top[p] = True
    top = list(top)
    if len(top) > MANY:
        parts = [p.split("/")[:-1] for p in top]
        same = [a[0] for a in itertools.takewhile(lambda a: len(set(a)) == 1, zip(*parts))]
        top = ["/".join(same) or "/"]
    return None if "/" in top else top


def where(folders, at, listing, broken, expected=None, marker=False):
    """(paths or None for the whole disk, result) of one case in the listing. folders: the ones that the case can have on the disk. expected: the
    record's result, which says of a broken image whether an object that Linux did not read, or whose attributes it did not get, is one that
    fails. marker: an empty folder of the case only marks that the disk has it: the form is in the volume's own structures, or in the object
    that the tally names."""
    if not listing.opens:
        return None, "refuses"
    if listing.ranges:   # a container's disk has no paths: the case is about the whole disk
        return None, "error-on-access" if broken and listing.lost else "reads-as-valid"
    at = re.sub(r"#\d+$", "", at or "")
    there = [f for f in folders if f in listing.lines]
    own = there or [at]
    if there and marker and all(len(listing.below(f)) == 1 for f in there):
        own = [] if at in there else [at]
    own = [p for p in own if p in listing.lines and p != "/"]
    bad = {p for p in listing.fails if any(covers(o, p) for o in own)} or (listing.fails if broken else None)
    if broken and not bad and expected in ("error-on-access", "refuses"):
        bad = listing.limited | listing.unread
    if broken and not bad and listing.label_error:   # the volume's label fails (exfat CharacterCount above 11): what fails is the volume
        return ["volume"], "error-on-access"
    if bad:
        return top_paths(bad), "error-on-access"
    return own or None, "reads-as-valid"


def derive(slug, build, view, tally, catalog, design=None, readme=None, images=()):
    """(block, [(case, field, why)] of what was not derived). view: the Listing. images: the manifest's."""
    design, missing, entries = design or {}, [], []
    aimed = fl.aimed_cases(build, catalog.names)
    rows = catalog.names + merged_rows(catalog.went, catalog.names)   # a merged case's paths have the objects of the case merged into it
    folders = {c: fl.case_paths(build, c, rows) for c in aimed}
    own, lacked = catalog.of_disk(slug, images, aimed, view, folders)
    missing += lacked
    rows_of = collections.defaultdict(list)   # the format's own reading, then expect.tsv over it
    for source in (own, catalog.hand):
        for k, rows in source.items():
            rows_of[k] += rows
    for case in aimed:
        lack = lambda field, why: missing.append((case, field, one_line(why)))  # noqa: E731
        broken, said = broken_image(case), catalog.expected(case)
        e = {"id": case, "class": casebook.class_of(case)}
        if e["class"] is None:
            del e["class"]
            lack("class", "it is no case name, and names.tsv has no newer one")
        elif case not in catalog.cases:
            lack("result", "the catalog has no record of it")
        at = ((tally or {}).get("cases") or {}).get(case, {}).get("at")
        if at is None:
            lack("paths", "the tally has no entry for it")
        paths, result = where(folders[case], at, view, broken, said.get("result"), not broken and catalog.folder.name == "ext4")
        e.update({"paths": paths} if paths else {"volume": True})
        e["result"] = result
        if broken:
            edit = catalog.edit(slug, case, design, readme)
            if edit and len(edit) <= LONGEST_EDIT:
                e["edit"] = edit
                named = [p for p in dict.fromkeys(x.rstrip(".,;:") for x in re.findall(r"/[A-Za-z][\w./-]*", edit)) if p in view.lines]
                if not paths and result == "reads-as-valid" and named and catalog.folder.name == "ext4":
                    e = {**{k: v for k, v in e.items() if k != "volume"}, "paths": named}   # the edit says which object it changed
            else:
                lack("edit", "longer than %d characters" % LONGEST_EDIT if edit else "neither the design nor the readme has it")
        elif catalog.rules.get(case, "-") not in ("-", ""):
            e["holds"] = catalog.rules[case]
        elif (catalog.checklist.get(case) or {}).get("form"):
            e["form"] = one_line(catalog.checklist[case]["form"])
        else:
            lack("form", "no tally rule, and no form in the checklist")
        if said.get("basis") in BASES:
            e["basis"] = said["basis"]
        for field in ("fails", "still_reads") if broken else ():
            if said.get(field):
                e[field] = one_line(said[field])
            else:
                lack(field, "the record has none")
        if broken:
            e["limit"] = casebook.limit(catalog.cases.get(case), sum(i.get("bytes") or 0 for i in images))
        mistake = one_line((catalog.cases.get(case) or {}).get("mistake") or "")
        if mistake:
            e["mistake"] = mistake
        else:
            lack("mistake", "the record has none")
        shows = one_line((design.get("shows") or {}).get(case) or mistake)
        proof = catalog.proof(slug, case, design, shows)
        if proof is None:
            lack("proven", "the proof kind of the catalog's table is not known")
        else:
            e["proven"] = proof is True
            if proof is not True:
                e["unproven"] = proof
        hand = [*((k, v) for k, v in own.get((slug, case), []) if k != "basis" or "basis" not in e), *catalog.hand.get(("*", case), []), *catalog.hand.get((slug, case), [])]
        seen_as = e["result"]
        for key, value in hand:
            if key in WHOLE:
                continue
            missing = [m for m in missing if m[:2] != (case, key)]
            override(e, key, value)
        if said.get("result") and e.get("result") != said["result"]:
            lack("result", f"{e.get('result')}, and the record says {said['result']}")
        if e.get("unproven") == "judged" and e["result"] == "refuses" and catalog.refused_twice(slug, case) and not any(k == "proven" for k, _ in hand):
            e["proven"] = True   # two outside readers refuse it: proof enough for this answer only (NOTE-12 ruling 10)
            del e["unproven"]
        if e.get("proven") and "lenient" in e and "boot" not in e and catalog.strict(slug, case, shows):   # the mistake is a right answer; to refuse a volume for its boot catalog is none
            e.update(proven=False, unproven="choice")
        if not catalog.proof_of_right and e.get("proven") and "lenient" in e and seen_as != "reads-as-valid" and not any(k == "proven" for k, _ in hand):
            e.update(proven=False, unproven="choice")   # its wrong reader was compared with the error, and not with the lenient answer
        if e.get("proven") and e["result"] == "reads-as-valid" and broken and "paths" not in e and view.unread and not any(k == "proven" for k, _ in hand):
            e.update(proven=False, unproven="not-in-view")
        entries.append({k: e[k] for k in KEYS if k in e})
    held = (tally or {}).get("cases") or {}   # what is not compared holds on every disk with the case; a correction by `*` only where the disk was made for it
    linux = "ok" if view.opens else "refuses"
    block = {"open": linux}
    for (fixture, case), rows in sorted(rows_of.items()):
        for key, value in rows if fixture == slug or fixture == "*" and (case in aimed or case in held) else ():
            if fixture == "*" and key != "not_compared" and case not in aimed:
                continue
            if key == "open":
                block["open"] = value
            elif key in WHOLE:
                found = json.loads(value)
                if key == "not_compared" and fixture == "*" and case not in aimed:   # a disk that only contains the case may have it elsewhere
                    found = [x for x in found if x.get("path", "volume") == "volume" or x["path"] in view.lines]
                if found:
                    block.setdefault(key, []).extend({"case": case, **x} for x in found)
    wrong = block["open"] != linux
    if block["open"] == "ok" and any(e["result"] == "refuses" and "lenient" in e for e in entries):
        block["open"] = "refuses"   # the strict answer; the listing is the lenient one
    if block["open"] != linux:
        block["linux"] = linux
    same = lambda x: x["path"] == "volume" and "value" in x and x["value"] is None and view.head.get(x["field"]) is None  # noqa: E731   the listing has none either
    changed = [x["path"] for x in block.get("right", []) if not same(x)] + [x["path"] for x in block.get("not_compared", []) if x["case"] not in aimed and "path" in x]
    everywhere = [x for when, x in catalog.not_compared if holds_when(when, view.head)]
    if everywhere or "not_compared" in block:
        block["not_compared"] = [*everywhere, *block.get("not_compared", [])]
    for e in entries:   # its wrong reader was compared with Linux's listing, and not with what is right here
        at = e.get("paths", ["/"])
        if not catalog.proof_of_right and e.get("proven") and (wrong or any(q == "volume" or covers(p, q) or covers(q, p) for p in at for q in changed)) \
                and not any(k == "proven" for f in ("*", slug) for k, _ in catalog.hand.get((f, e["id"]), [])):
            e.update(proven=False, unproven="no-reader")
        named = {(x["path"], f) for x in [*block.get("right", []), *e.get("lenient", []), *(x for a in e.get("also", []) for x in a)] for f in [x.get("field"), *x.get("line", {})]}
        none = catalog.against_none(slug, e["id"])
        if e.get("proven") and none and not named & set(none) and not any(k == "proven" for f in ("*", slug) for k, _ in catalog.hand.get((f, e["id"]), [])):
            e.update(proven=False, unproven="not-in-view")   # null in the listing is not compared: `right` has to say that there is none
    if view.opens:
        orphans = no_case(build, view, catalog, folders, aimed)
        if orphans:
            block["no_case"] = orphans
    return {**{k: block[k] for k in ("open", "linux", "right", "not_compared", "no_case") if k in block}, "cases": entries}, missing


def override(entry, key, value):
    if key not in KEYS or key == "id":
        raise fl.Fatal(f"expect.tsv: no such key: {key}")
    try:
        value = json.loads(value)
    except ValueError:
        pass
    for other in {"paths": ("volume",), "volume": ("paths",), "holds": ("edit", "form"), "edit": ("holds", "form"), "form": ("holds", "edit")}.get(key, ()):
        entry.pop(other, None)
    entry.pop(key, None)
    if value != "-":
        entry[key] = value
        if key == "boot":   # it stands in the disk, at no path
            entry.pop("paths", None)
            entry["volume"] = True
    if key == "proven" and value is True:
        entry.pop("unproven", None)
    if key == "unproven" and value != "-":
        entry["proven"] = False


# ---- checking ------------------------------------------------------------------------------------------------------------------

def hides(left):
    """Why an object of `not_compared` leaves out more than a field that nothing defines; None when it does not."""
    if left["field"] == "errors":
        return "whether an object fails is an answer, strict or lenient, and not a field to leave out"
    if left.get("below") and left.get("path") == "/":
        return f"{left['field']} of every object: a field of the whole format is in not-compared.tsv"
    if left["field"] == "name" and left.get("path") in (None, "volume", "/"):
        return "a name is left out for one object, or with `below` for what is in one folder"
    return None


def problems(block, aimed, view):
    """What is inconsistent in a block, as (code, message); the schema has the words and types. view: the Listing."""
    out = []
    add = lambda code, msg: out.append((code, msg))  # noqa: E731
    said = block.get("linux", block["open"])   # `linux`: what it did, where that is not right
    if said != ("ok" if view.opens else "refuses"):
        add("expect-open", f"`open` says {said}, and the view " + ("lists objects" if view.opens else "has no listing"))
    if block.get("linux") == block["open"]:
        add("expect-open", "`linux` repeats `open`")
    right = block.get("right", [])
    fixed = {x["path"] for x in right}
    named = fixed | {x["path"] for e in block["cases"] for x in e.get("lenient", []) if "line" in x}   # objects that an answer adds
    lines_of = {x["path"] for x in right if "line" in x}
    for x in right:
        if sum(k in x for k in FORMS) != 1 or ("value" in x) != ("field" in x):
            add("expect-right", f"{x['case']}: {x['path']}: a correction has a field with its value, or `absent`, or `optional`, or a `line`")
        if "nth" not in x and x["path"] != "volume" and view.opens and (x["path"] in view.lines) == ("line" in x) and not ("optional" in x and x["path"] in lines_of):   # with `nth`: below, with the path's other lines
            add("expect-right", f"{x['case']}: {x['path']} " + ("is in" if "line" in x else "is not in") + " the view")
    for path, xs in of_paths(right).items():
        added = {place(x) for x in xs if "line" in x and ("nth" in x or path not in view.lines)}
        most = view.times(path) + len(added)
        if any("nth" in x for x in xs) and added != set(range(view.times(path) + 1, most + 1)):
            add("expect-right", f"{path}: a `line` with `nth` is the next one of its path, and the view has {view.times(path)}")
        for x in xs:
            if "line" not in x and x.get("nth", 0) > most:
                add("expect-right", f"{x['case']}: {path} has no line {x['nth']} in the view")
        for n, x in enumerate(xs):
            for y in xs[:n]:
                a, b = stated(x), stated(y)
                if None not in (place(x), place(y)) and place(x) != place(y):
                    continue
                if ("absent" in a) != ("absent" in b) or any(a[k] != b[k] for k in a.keys() & b.keys()):
                    add("expect-right", f"{' and '.join(dict.fromkeys((y['case'], x['case'])))}: two corrections of {path} that do not agree")
    for e in block["cases"]:
        if "basis" in e and e["basis"] not in BASES:
            add("expect-basis", f"{e['id']}: no such basis: {e['basis']}")
        if "class" in e and e["class"] != casebook.class_of(e["id"]):
            add("expect-class", f"{e['id']}: `class` is {e['class']}")
        if "may_refuse" in e and (e["result"] != "reads-as-valid" or block["open"] == "refuses"):
            add("expect-result", f"{e['id']}: `may_refuse` is the second answer of a disk that reads as listed")
        for answer in e.get("also", []):
            for x in answer:
                if sum(k in x for k in FORMS) != 1 or ("value" in x) != ("field" in x) or "optional" in x:
                    add("expect-also", f"{e['id']}: {x['path']}: a change has a field with its value, or `absent`, or a `line`")
                there = x["path"] in {"volume", *view.lines, *fixed, *(y["path"] for y in answer if "line" in y and y is not x)} - ({y["path"] for y in right if "absent" in y} - lines_of)
                if "nth" not in x and view.opens and there == ("line" in x):
                    add("expect-also", f"{e['id']}: {x['path']} " + ("is in" if "line" in x else "is not in") + " the view")
                if errors_of(x) and not fails({"errors": errors_of(x)}):
                    add("expect-also", f"{e['id']}: {x['path']}: `errors` has a value that no test takes for an error")
            if not answer or all(x in right or {**x, "case": e["id"]} in right for x in answer):
                add("expect-also", f"{e['id']}: an answer of `also` changes nothing")
        if "may_refuse" in e and not isinstance(e["may_refuse"], str):
            add("expect-result", f"{e['id']}: `may_refuse` says why a reader may refuse the disk")
        if "boot" in e:
            if "volume" not in e or e["result"] != "error-on-access":
                add("expect-boot", f"{e['id']}: `boot` goes with `volume` and the result error-on-access")
            if e["boot"] is not True and not (isinstance(e["boot"], list) and e["boot"]):
                add("expect-boot", f"{e['id']}: `boot` is true or a list of boot entries")
            gone = sorted(set(e["boot"]) - view.boots) if isinstance(e["boot"], list) else []
            if gone:
                add("expect-boot", f"{e['id']}: the view has no boot entry {', '.join(map(str, gone))}")
    for x in block.get("not_compared", []):
        if isinstance(x, dict) and hides(x):
            add("expect-not-compared", f"{x.get('case')}: `not_compared`: {hides(x)}")
        if isinstance(x, dict) and "case" in x and "path" in x and x["path"] != "volume" and view.opens and x["path"] not in view.lines and x["path"] not in named:
            add("expect-not-compared", f"{x['case']}: `not_compared` names {x['path']}, which is not in the view")
        elif isinstance(x, dict) and "path" in x and x["field"] == "name" and x.get("below") and not any(p != x["path"] and covers(x["path"], p) for p in [*named, *view.lines]):
            add("expect-not-compared", f"{x.get('case')}: `not_compared` leaves out the names below {x['path']}, and nothing is there")
    for code, who, changes in [("expect-right", "right", right), *(("expect-lenient", e["id"], e["lenient"]) for e in block["cases"] if "lenient" in e)]:
        for path in sorted(optional(changes)):
            if path in ("volume", "/") or any("absent" in x and x["path"] == path for x in [*right, *changes]) or any("nth" in x for x in changes if "optional" in x and x["path"] == path):
                add(code, f"{who}: {path}: `optional` is about an object that a reader may leave out, with all lines of its path: not the volume, the root, or one that is `absent`")
    sound = {x["path"] for x in right if x.get("absent") and "nth" not in x or x.get("field") == "errors" and not fails({"errors": x["value"]})}   # fails, or is there, for Linux alone
    faulty = [p for e in block["cases"] if e["result"] == "error-on-access" for p in e.get("paths", [])]
    for e in (e for e in block["cases"] if "lenient" in e):
        for x in e["lenient"]:
            if sum(k in x for k in FORMS) != 1 or ("value" in x) != ("field" in x):
                add("expect-lenient", f"{e['id']}: {x['path']}: a change has a field with its value, or `absent`, or `optional`, or a `line`")
            if errors_of(x) and not fails({"errors": errors_of(x)}):
                add("expect-lenient", f"{e['id']}: {x['path']}: `errors` has a value that no test takes for an error")
            added = {y["path"] for y in [*right, *e["lenient"]] if "line" in y and y is not x}
            if x["path"] != "volume" and "nth" not in x and ("line" in x and x["path"] in view.lines or "line" not in x and x["path"] not in {*view.lines, *added}):
                add("expect-lenient", f"{e['id']}: {x['path']} " + ("is in" if "line" in x else "is not in") + " the view")
        if e["result"] == "reads-as-valid":
            add("expect-lenient", f"{e['id']}: a lenient answer stands beside a strict one, which is a fault")
        if e["result"] == "error-on-access" and "paths" not in e and "boot" not in e and not view.lost and all(any(covers(p, f) for p in faulty) for f in view.fails):
            add("expect-lenient", f"{e['id']}: no object is named that fails for a strict reader")
        for p in e.get("paths", []) if e["result"] == "error-on-access" else []:   # each is the one object that fails
            if p == "volume":
                if not any(x["path"] == "volume" and x.get("value") is not None for x in e["lenient"]):
                    add("expect-lenient", f"{e['id']}: a fault in the volume's fields, and no value of one")
            elif view.times(p) > 1 or p not in view.fails and any(covers(p, f) and f not in sound for f in view.fails):
                add("expect-lenient", f"{e['id']}: {p} is not one object that fails: " + (f"the view has it {view.times(p)} times" if view.times(p) > 1 else "name what fails below it"))
    ids = [e["id"] for e in block["cases"]]
    for i in sorted({i for i in ids if ids.count(i) > 1}):
        add("expect-case", f"two entries for {i}")
    for i in sorted(set(aimed) ^ set(ids)):
        add("expect-case", f"{i}: " + ("the build log does not introduce it" if i in ids else "introduced by the build log, and has no entry"))
    for e in block["cases"]:
        i, at = e["id"], e.get("paths", ["/"])
        if (e["result"] == "refuses") != (block["open"] == "refuses") and not (e["result"] != "refuses" and may_open(block)):
            add("expect-result", f"{i}: result {e['result']}, and `open` says {block['open']}")
            continue
        for p in e.get("paths", []) if view.opens else []:
            if p not in view.lines and p not in fixed and not (p == "volume" and ("lenient" in e or view.label_error)):
                add("expect-path", f"{i}: {p} is not in the view")
        if e["result"] == "error-on-access" and "boot" not in e and not ("lenient" in e and "paths" in e) and not any(covers(p, f) for p in at for f in fixed | view.fails | view.limited | view.unread) \
                and not ("volume" in at and view.label_error) and not view.lost:
            add("expect-result", f"{i}: error-on-access, and the view has no error there")
    return out


TIMES, EARLIER = ("mtime", "atime", "ctime", "btime"), datetime.timedelta(days=60)


def moment(text):
    """A time of a log or a listing, to the second; None for one that is no such text."""
    try:
        return datetime.datetime.fromisoformat(re.match(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d", text)[0])
    except (TypeError, ValueError):
        return None


def old_times(block, build):
    """[(case, path, field, time)] of the answers that the clock gave before this disk's build began, though not long before: they were read from
    a disk that the build replaced, unless the view has them too. A round time (a date, or one that the design sets) tells nothing. Nor does a
    disk that was copied from a stored one or that a closed writer made: its times are older than its log."""
    began = [m for e in (build or {}).get("log") or [] if isinstance(e, dict) and (m := moment(e.get("timestamp")))]
    if not began or "base_fixture" in build or "closed" in build:
        return []
    answers = [(x.get("case"), x) for x in block.get("right", [])]
    for e in block["cases"]:
        answers += [(e["id"], x) for changes in (e.get("lenient", []), *e.get("also", [])) for x in changes]
    return [(case, x["path"], k, v) for case, x in answers for k, v in stated(x).items()
            if k in TIMES and (m := moment(v)) and (m.minute or m.second) and EARLIER > min(began) - m > datetime.timedelta(seconds=2)]   # FAT counts in steps of 2 s


def other_image(catalog, slug, manifest, block):
    """What answers-of.tsv of the catalog says against the answers of this disk, or None. The table has the SHA-256 of the image from which a strict
    reader last gave the right answers (`image`, `sha256`, those of several files joined by commas). A catalog without the table has no such reader."""
    table = Path(catalog) / "answers-of.tsv"
    if not table.is_file() or not (block.get("right") or any(k in e for e in block["cases"] for k in ("lenient", "also"))):
        return None
    held = dict(x.split("\t")[:2] for x in table.read_text(encoding="utf-8").splitlines()[1:])
    now = images_of(manifest)
    return None if held.get(slug) == now else "no strict reader has read the answers from this image" + (f": it read {held[slug][:12]}..., the image is {now[:12]}..." if slug in held else "")


def images_of(manifest):
    return ",".join(e["sha256"] for e in manifest["images"])


def may_open(block):
    """Whether a lenient reader may open the volume: each entry that has it refused has a lenient answer."""
    refused = [e for e in block["cases"] if e["result"] == "refuses"]
    return bool(refused) and all("lenient" in e for e in refused)


def errors_of(change):
    """The value that a change of the listing gives `errors`; None when it gives none."""
    return change.get("value") if change.get("field") == "errors" else change.get("line", {}).get("errors")


def still_failing(entries):
    """{path: its errors} of the objects that fail for a lenient reader too: `lenient` gives them `errors` with a value."""
    out = {}
    for x in (x for e in entries for x in e.get("lenient", [])):
        if x.get("field") == "errors" or "errors" in x.get("line", {}):
            out[x["path"]] = errors_of(x)
    return {p: v for p, v in out.items() if fails({"errors": v})}


def lacks(line, known=False):
    """What a listing's line does not say about its object, for a comparison with exact values; None when it says all. known: the block says
    itself that the object fails, so what hangs on the fault is not asked for."""
    if known and fails(line):
        return None if line.get("type") else "no type"
    if fails(line):
        return "still an error"
    need = {"file": ("size", "content"), "symlink": ("target",), "blockdev": ("size",), None: ("type",), "other": ("type",)}.get(line.get("type"), ())
    if unread(line):
        need = (*need, "content")
    return next((f"no {k}" for k in need if line.get(k) is None or k == "type"), None)


def without_values(block, entry, view):
    """The first object of an entry for which its lenient answer has no exact values, with what is missing; None when it has all. Of a volume that
    Linux does not open the lines are all in the block, so each needs its folder; whether an object is missing altogether nothing here can say."""
    whole = entry["result"] == "refuses"
    if whole and view.opens or "boot" in entry:   # no object of the listing hangs on a fault of the boot catalog
        return None
    known = set(still_failing([entry])) | ({x["path"] for x in block.get("right", []) if errors_of(x)} if whole else set())
    seen = {} if whole else {p: x for p, x in view.unsure.items() if any(covers(q, p) for q in entry.get("paths", ["/"]))}
    mine = lambda x: whole or "case" not in x or x["case"] == entry.get("id") or any(covers(q, x["path"]) for q in entry.get("paths", ["/"]))  # noqa: E731
    for x in [*filter(mine, block.get("right", [])), *entry["lenient"]]:
        if "optional" in x:
            continue
        if "absent" in x:
            seen.pop(x["path"], None)
        elif not whole and x.get("field") == "errors" and x["path"] not in seen and any(covers(q, x["path"]) for q in entry.get("paths", ["/"])):
            seen[x["path"]] = {"type": "dir", "errors": x["value"]}   # `right` has it fail; all else is in the listing
        elif x["path"] != "volume" and ("line" in x or x["path"] in seen):
            seen[x["path"]] = {**seen.get(x["path"], {}), **(x["line"] if "line" in x else {x["field"]: x["value"]})}
    if whole and not seen:
        return "no listing"
    said = {x["path"] for x in block.get("not_compared", []) if isinstance(x, dict) and "path" in x and x["field"] in ("size", "content")}   # what nothing defines has no value
    for path, line in sorted(seen.items()):
        if path in said:
            continue
        folder = path.rsplit("/", 1)[0]
        why = lacks(line, path in known) or (f"{folder} is not listed" if whole and folder and folder not in seen else None)
        if why:
            return f"{path}: {why}"
    return None


def answers(block, view):
    """What keeps a block from one definitive answer for each case, as (case, kind, message). several: `not_compared` hides an answer. values: a lenient
    answer without its exact values. unchecked (of_fixture): the listing or the tally was not found."""
    out = [(x.get("case", "-"), "several", f"`not_compared`: {hides(x)}") for x in block.get("not_compared", []) if isinstance(x, dict) and hides(x)]
    for e in block["cases"]:
        why = without_values(block, e, view) if "lenient" in e and e["result"] != "reads-as-valid" else None
        if why:
            out.append((e["id"], "values", why))
    return out


# ---- a test loop's decision ----------------------------------------------------------------------------------------------------

def of_paths(corrections):
    out = collections.defaultdict(list)
    for x in corrections:
        out[x["path"]].append(x)
    return out


def optional(changes):
    """The paths of the objects that a reader may leave out: `optional`. All else that is said of them is about a reader that lists them."""
    return {x["path"] for x in changes if x.get("optional")}


def place(correction):
    """Which of its path's lines a correction is about; None: each."""
    return correction.get("nth", 1 if "line" in correction else None)


def stated(correction):
    """{field: value} of a correction; null in a `line` says nothing, as in the listing."""
    if "field" in correction:
        return {correction["field"]: correction["value"]}
    return {"absent": True} if "absent" in correction else {k: v for k, v in correction.get("line", {}).items() if v is not None}


def corrected(block, want):
    """The view's lines with the block's corrections: what is right, where Linux's listing is not. Where the volume does not open for Linux, or
    has to be refused, only the corrections are known. A line that is not the first of its path has its place in the listing as `nth`."""
    if block.get("open", "ok") != "ok":
        want = [{"volume": {}}]
    return applied(block.get("right", []), want)


def applied(here, want):
    """The listing's lines with these corrections. An `optional` object stays: judge() knows that it may be missing."""
    gone, put = {(x["path"], place(x)) for x in here if x.get("absent")}, collections.defaultdict(dict)
    for x in here:
        if "field" in x:
            put[x["path"], place(x)][x["field"]] = x["value"]
    new = {}
    for x in here:
        if "line" in x:
            new[x["path"], place(x)] = {**new.get((x["path"], place(x)), {}), **x["line"]}
    first, *rest = want
    if put.get(("volume", None)):
        key = next((k for k in ("volume", "disk") if first.get(k)), None)
        first = {**first, key: {**first[key], **put["volume", None]}} if key else {**first, **put["volume", None]}
    out, seen = [], collections.Counter()
    for line in rest:
        if "boot" in line:   # a boot entry is no part of the listing
            continue
        path = line["path"]
        seen[path] = line.get("nth", seen[path] + 1)
        at = path, seen[path]
        if gone & {(path, None), at}:
            continue
        if at in new:   # a `line` for an object that is there changes that one
            line = {**line, **new.pop(at)}
        out.append({**line, "nth": seen[path]} if seen[path] > 1 else line)
    out += [{"path": path, **line, **({"nth": n} if n > 1 else {})} for (path, n), line in new.items()]
    return [first, *({**x, **put.get((x["path"], None), {}), **put.get((x["path"], x.get("nth", 1)), {})} for x in out)]


def all_faults(block):
    """Whether every case that the disk was made for is a fault. Then a reader that reports one for more than the damaged part, a folder above or the
    whole volume, hides nothing that has to be read. A fault of the boot catalog leaves the listing to be read."""
    return bool(block["cases"]) and all(e["result"] != "reads-as-valid" and "boot" not in e for e in block["cases"])


def strict_faults(entry, lines, entries):
    """Where a strict reader reports the entry's fault: the objects at its paths that fail in the listing, without those that another entry is closer
    to, and a path itself where nothing there does. A fault of the boot catalog is at no object."""
    if "boot" in entry:
        return set()
    near = lambda e, path: max((len(p) for p in e.get("paths", []) if covers(p, path)), default=0)  # noqa: E731
    rest = [e for e in entries if e is not entry and e["result"] == "error-on-access"]
    bad = [x["path"] for x in lines[1:] if fails(x) and near(entry, x["path"]) >= max((near(e, x["path"]) for e in rest), default=0)]
    return {q for p in entry.get("paths", ["/"]) if p != "volume" for q in [b for b in bad if covers(p, b)] or ([p] if "paths" in entry else [])}


def of_volume(entry):
    """The fields of the volume that only a lenient reader gives: for an entry whose `paths` have `volume`, those that `lenient` has a value for."""
    return [x["field"] for x in entry.get("lenient", []) if "volume" in entry.get("paths", []) and x["path"] == "volume"]


def held_to(block, want, reads_on):
    """(lines, corrections, faults, forced): what a reader has to give that is lenient for the entries with these ids and strict for the others, what
    the block corrected for that, {id: paths} of the faults that it reports, and the paths of those that the listing does not have."""
    entries = block["cases"]
    split = [e for e in entries if "lenient" in e]
    if any(e["result"] == "refuses" and e["id"] in reads_on for e in split):   # opened: the listing counts, where Linux has one
        block = {**block, "open": block.get("linux", "refuses")}
    lines = corrected(block, want)
    faults = {e["id"]: strict_faults(e, lines, entries) for e in entries if e["result"] == "error-on-access" and e["id"] not in reads_on}
    changes = [x for e in split if e["id"] in reads_on for x in e["lenient"]]
    changes += [{"path": "volume", "field": f, "value": None} for e in split if e["id"] in faults for f in of_volume(e)]
    at = {p for e in split for p in faults.get(e["id"], ())}
    lines = applied(changes, lines)
    still = still_failing([e for e in split if e["id"] in reads_on])
    if still:   # what hangs on the fault is not asked for, unless the answer gives it
        given = {(x["path"], k) for x in changes for k in stated(x)}
        lines = [{**x, **{k: None for k in hangs_on(still[x["path"]]) if k in x and (x["path"], k) not in given}} if n and x["path"] in still else x for n, x in enumerate(lines)]
    forced = {x["path"] for x in lines[1:] if x["path"] in at and not fails(x)}
    lines = [{**x, "errors": {"read": "EIO"}, "content": None} if n and x["path"] in forced else x for n, x in enumerate(lines)]
    return lines, block.get("right", []) + changes, faults, forced


def hangs_on(errors):
    """The fields that an object with these errors does not have."""
    ops = failed(errors)
    return {k for op in ops for k in (("xattrs",) if "xattr" in op.split(":")[0] else ("content", "target"))}


def answer(block, want, lenient=False):
    """The lines that a right reader gives, or None when it refuses the volume: a strict one, or one that is lenient wherever the block has a
    lenient answer. want: the view's lines."""
    if block["open"] == "refuses" and not (lenient and may_open(block)):
        return None
    return held_to(block, want, {e["id"] for e in block["cases"] if lenient and "lenient" in e})[0]


def reads_on(entry, lines, got, entries):
    """Whether a reader is lenient for the entry: it reports no error where a strict one does, nor for a folder above that it could not list. Of a
    fault in the volume's own fields: it gives a value for one. An error where a lenient reader has one too tells nothing. When that is all, the
    reader is lenient if it gives a value that only the lenient answer has."""
    faults, fields = strict_faults(entry, lines, entries), of_volume(entry)
    if fields and not faults:
        return any(record(got[0]).get(f) is not None for f in fields)
    still = still_failing([entry])
    if faults and faults <= still.keys():
        have, mine = grouped(lines), grouped(got)
        return any(g.get(k) is not None and not any(w.get(k) is not None and same(w[k], g[k], k == "content") for w in have.get(x["path"], []))
                   for x in entry["lenient"] for k, v in stated(x).items() if k != "errors" and v is not None for g in mine.get(x["path"], []))
    faults = faults - still.keys()
    return not any(fails(x) and x["path"] in faults or shut(x) and x["path"] not in still and any(covers(x["path"], p) for p in faults) for x in got[1:])


def zero_hash(length):
    h = hashlib.sha256()
    for k in range(0, length, 1 << 20):
        h.update(bytes(min(1 << 20, length - k)))
    return h.hexdigest()


def judge_disk(block, want, got, strict=False):
    """judge() for a disk whose listing has ranges and no files. got: {"disk": {"bytes", "sector_size", "parent_chain"}}, then the ranges that were read, each with `sha256` or
    `errors`; None: refused."""
    first, opens = block["cases"][0]["id"], block["open"] != "refuses"
    if got is None:
        return [] if not opens or any("may_refuse" in e for e in block["cases"]) else [(first, "refused; right is the disk")]
    if not opens and (strict or not may_open(block)):
        return [(first, "opened; right is a refusal")]
    w, g = {"parent_chain": [], **want[0]["disk"]}, got[0]["disk"]   # without the key the disk has no parent
    out = [(first, f"{k} is {g[k]}, not {w[k]}") for k in ("bytes", "sector_size", "parent_chain") if k in w and g.get(k, w[k]) != w[k]]
    for y in got[1:]:                                                  # a whole range, or a part of one without data
        at, n = y["range"]
        x = next((x for x in want[1:] if x["range"][0] <= at and at + n <= sum(x["range"])), None)
        if at + n <= w.get("bytes", 0) and not any(x["range"][0] < at + n and at < sum(x["range"]) for x in want[1:]):
            continue                                                   # bytes of the disk that no line has are not compared
        if not x or "sha256" in x and x["range"] != y["range"]:
            out.append((first, f"range {y['range']} is none of the listing's"))
        elif bool(x.get("errors")) != bool(y.get("errors")):
            out.append((first, f"range {y['range']} " + ("is an error; right is its data" if y.get("errors") else "has no error; right is one")))
        elif not x.get("errors") and y["sha256"] != (x.get("sha256") or zero_hash(n)):
            out.append((first, f"range {y['range']} has other data"))
    out += [(first, f"range {x['range']} was not read") for x in want[1:] if not any(x["range"][0] <= y["range"][0] < sum(x["range"]) for y in got[1:])]
    return out


def judge(block, want, got, strict=False):
    """judge_one() for each right answer of the block: as it stands, and with the answers of `also`, of each entry at most one."""
    if any("range" in x for x in [*want, *(got or [])]):
        return judge_disk(block, want, got, strict)
    if got is None and block["open"] != "refuses" and any("may_refuse" in e for e in block["cases"]):
        return []
    out = judge_one(block, want, got, strict)
    for e in block["cases"]:
        best = block
        for changes in e.get("also", []) if out and got is not None else []:
            other = with_answer(block, changes)
            said = judge_one(other, want, got, strict)
            if len(said) < len(out):
                best, out = other, said
        block = best
    return out


def with_answer(block, changes):
    """The block with one answer of `also` in place of what it says of the same fields."""
    new = {(x["path"], place(x), k) for x in changes for k in stated(x)}
    gone = {x["path"] for x in changes if "absent" in x}
    return {**block, "right": [*(x for x in block.get("right", []) if x["path"] not in gone and ("field" not in x or (x["path"], place(x), x["field"]) not in new)), *changes]}


def judge_one(block, want, got, strict=False):
    """The reference of the comparison that a test does (docs/using-the-sets.md): [(case id or None, message)], [] when the reader is
    right. want: the view's lines, first line included. got: None when the reader refused the volume, else its lines in the same form;
    a field that it leaves out is one that it does not report, and is not compared. strict: a `lenient` answer does not count."""
    entries = block["cases"]
    if record(want[0]).get("space") and (any(e.get("class", "VAL") != "VAL" for e in entries) or any(fails(x) for x in want[1:])):   # only of a sound disk that was read whole
        want = [{**want[0], "volume": {k: v for k, v in want[0]["volume"].items() if k != "space"}}, *want[1:]]
    word, opened = block["open"], not strict and may_open(block)
    if word == "refuses" and got is None:
        return []
    if word == "refuses" and not opened:
        return [(e["id"], "opens; a right reader refuses it") for e in entries if e["result"] == "refuses"] or [(None, "opens; a right reader refuses it")]
    if got is None:
        return [] if all_faults(block) else [(entries[0]["id"] if len(entries) == 1 else None, "refused; a right reader opens it")]
    complete = opened or word == "ok"
    mild = {e["id"] for e in entries if opened and "lenient" in e and e["result"] == "refuses"}
    listed = held_to(block, want, mild)[0]
    if not strict:
        mild |= {e["id"] for e in entries if "lenient" in e and e["result"] == "error-on-access" and reads_on(e, listed, got, entries)}
    want, corrections, faults, forced = held_to(block, want, mild)
    faults = {p for paths in faults.values() for p in paths} if all_faults(block) else set()   # of which a folder above may fail instead
    fixed = collections.defaultdict(dict)   # {(path, place): {field: whether it has to be null}}
    for x in corrections:
        fixed[x["path"], place(x)].update({k: "field" in x and v is None for k, v in stated(x).items()})
    want_by, out = grouped(want), []
    got_by = any_name(block, want_by, grouped(got))
    spared = [p for p in optional(corrections) if p not in got_by]   # not listed, and right so: with what is below it
    named = lambda path: any(e["result"] == "error-on-access" and e["id"] not in mild and any(covers(p, path) for p in e.get("paths", [])) for e in entries)  # noqa: E731
    due = lambda path: any(fails(x) or named(path) and (limited(x) or unread(x)) for x in want_by.get(path, []))  # noqa: E731
    still = still_failing([e for e in entries if e["id"] in mild])   # of a folder that fails there, the block says what is in it
    closed = [p for p, lines in want_by.items() if any(map(shut, lines)) and p not in still]   # and folders of which the reader's error is itself a difference:
    closed += [p for p, lines in got_by.items() if any(map(shut, lines)) and not due(p)]
    unknown = [p for p, lines in want_by.items() if any(map(shut, lines)) and p not in forced and p not in still]   # nobody knows what is in these
    for path in sorted(set(want_by) | set(got_by)):
        w, g = want_by.get(path, []), got_by.get(path, [])
        if not g and any(covers(p, path) for p in spared):
            continue
        if not g and any(path != f and covers(f, path) for f in closed) or not w and any(path != f and covers(f, path) for f in unknown):
            continue   # below a folder that Linux could not list, or that the reader could not: the folder's own difference says that
        if not w and not complete:
            continue   # nothing is listed: only the block's own lines are known
        owners, ways = owners_of(entries, path), []
        for pairs in pairings(w, g):
            ways.append([])
            for one, other in pairs:
                here = {**fixed.get((path, None), {}), **fixed.get((path, one.get("nth", 1)), {})} if one and fixed else {}
                for field, message in differences(one, other, named(path), [k for k, null in here.items() if null]):
                    if field == "errors" and any(map(shut, g)) and any(path != p and covers(path, p) for p in faults):
                        continue   # the fault of what is below, reported for the whole folder
                    if not left_out(block, path, field, one) or field in here:
                        ways[-1].append(message if field or not w or not g else f"there {len(g)} times, not {len(w)}")
            if not ways[-1]:
                break
        for message in dict.fromkeys(min(ways, key=len)):
            out += [(e["id"], f"{path}: {message}") for e in owners] or [(None, f"{path}: {message}")]
    return out


def left_out(block, path, field, line):
    """Whether the block does not compare this field: nowhere, or not of this object."""
    for x in block.get("not_compared", []):
        if x == field:
            return True
        if isinstance(x, dict) and x["field"] == field and x.get("type", (line or {}).get("type")) == (line or {}).get("type"):
            at = x.get("path")
            if at is None and path != "volume" or at is not None and (
                    path not in ("volume", at) and covers(at, path) if x.get("below") else path == at and x.get("nth", (line or {}).get("nth", 1)) == (line or {}).get("nth", 1)):
                return True
    return False


def any_name(block, want, got):
    """The reader's objects, those whose name is not compared (`name` in `not_compared`) under the listing's path. In one folder they are paired so
    that the fewest differences are left, each with one of its type (`any_tree`). A row with `below` is about all names below its folder."""
    rows = [x for x in block.get("not_compared", []) if isinstance(x, dict) and x["field"] == "name"]
    for x in sorted((x for x in rows if x.get("below")), key=lambda x: len(x["path"])):
        got = any_tree(block, x["path"], want, got)
    unnamed = [x["path"] for x in rows if not x.get("below")]
    up = lambda path: path.rsplit("/", 1)[0]  # noqa: E731
    for folder in sorted({up(p) for p in unnamed}, key=len):
        paths = sorted(p for p in set(unnamed) if up(p) == folder and p in want and p not in got)
        others = [p for p in got if p not in ("volume", "/") and up(p) == folder and p not in want]
        if not paths:
            continue
        others += [None] * (len(paths) - len(others))
        apart = lambda p, o: o is None or None not in (kinds := (kind(want[p][0]), kind(got[o][0]))) and kinds[0] != kinds[1]  # noqa: E731
        far = lambda pairs: sum(99 if apart(p, o) else len(list(differences(want[p][0], got[o][0]))) for p, o in pairs)  # noqa: E731
        ways = (tuple(zip(paths, way)) for way in (itertools.permutations(others, len(paths)) if len(others) <= 6 else [others]))
        best = min(ways, key=far)
        short = any(apart(p, o) for p, o in best)   # then one that failed without a type stands in for nothing
        new = {o: p for p, o in best if not apart(p, o) and not (short and kind(want[p][0]) and not kind(got[o][0]))}
        got = {next((n + path[len(o):] for o, n in new.items() if covers(o, path)), path): lines for path, lines in got.items()}
    return got


def any_tree(block, top, want, got):
    """The reader's objects, those below the folder `top` under the listing's paths: the same tree, whatever the names. In each folder an object is
    paired by its name, else with one that has the same tree below it, else with an equal one, else with the one that differs least, always of the same
    type. One without a type, because it failed, is paired last, and only when there are enough of them for all that is left: it stands in for nothing."""
    inside = [{p: lines[0] for p, lines in side.items() if p not in ("volume", top) and covers(top, p)} for side in (want, got)]
    up = lambda path: path.rsplit("/", 1)[0] or "/"  # noqa: E731
    known = [x for side in inside for x in side.values()]
    keys = [k for k in sorted(set.intersection(*map(set, known)) - {"path", "nth", "errors"} if known else ())   # what both sides say of each object
            if all(isinstance(x[k], (str, int)) for x in known) and not any(left_out(block, p, k, x) for p, x in inside[0].items())]
    own = [{p: json.dumps([x[k] for k in keys]) for p, x in side.items()} for side in inside]
    trees, children = [{}, {}], [collections.defaultdict(list), collections.defaultdict(list)]
    for side, tree, below in zip(own, trees, children):
        for p in sorted(side, key=lambda p: (-p.count("/"), p)):
            tree[p] = hashlib.sha256(json.dumps([side[p], sorted(tree[c] for c in below[p])]).encode()).hexdigest()
            below[up(p)].append(p)
    out, todo = {p: lines for p, lines in got.items() if p not in inside[1]}, [(top, top)]
    while todo:
        folder, other = todo.pop()
        left, right = ({p.rsplit("/", 1)[1]: p for p in sorted(below[at])} for below, at in zip(children, (folder, other)))
        pairs = [(left.pop(name), right.pop(name)) for name in sorted(left.keys() & right.keys())]
        for w_key, g_key in (trees, own, ({}, {}), (None, None)):
            alike, last = collections.defaultdict(list), w_key is None
            for p in right.values():
                alike[None if last else (g_key.get(p), kind(inside[1][p]))] += [p] if last or kind(inside[1][p]) else []
            if last and sum(not kind(inside[1][q]) for q in right.values()) < sum(bool(kind(inside[0][p])) for p in left.values()):
                break
            for name, p in list(left.items()):
                best, least, key = None, None, None if last else (w_key.get(p), kind(inside[0][p]))
                for q in alike[key][:200]:   # of so many equal ones the first is as good
                    if last and kind(inside[0][p]) and kind(inside[1][q]):
                        continue
                    far = sum(not left_out(block, p, k, inside[0][p]) for k, _ in differences(inside[0][p], inside[1][q]))
                    if least is None or far < least:
                        best, least = q, far
                    if not far:
                        break
                if best and not (least and w_key is trees[0]):
                    alike[key].remove(best)
                    del left[name], right[best.rsplit("/", 1)[1]]
                    pairs.append((p, best))
        pairs += [(folder.rstrip("/") + "/" + name, q) for name, q in right.items()]
        out.update((p, got[q]) for p, q in pairs)
        todo += pairs
    seen = {id(lines) for lines in out.values()}
    return {**out, **{p: lines for p, lines in got.items() if id(lines) not in seen}}   # what is in a folder that the reader does not list


def kind(line):
    """The type of an object, None where the line does not know it."""
    return None if "lstat" in failed(line.get("errors")) else line.get("type")


def pairings(want, got):
    """The ways to pair the lines of one path, (the listing's or None, the reader's or None) each, in the folder's order first: the order in
    which a reader gives equal names is no difference. Of more than six lines only the first way is tried."""
    most = max(len(want), len(got))
    want, got = ([*lines, *[None] * (most - len(lines))] for lines in (want, got))
    return (zip(way, got) for way in (itertools.permutations(want) if most <= 6 else [want]))


def grouped(lines):
    """{path: its lines}: a path has several when a broken folder has a name twice. The first line's record is under `volume`."""
    out = {}
    for n, line in enumerate(lines):
        if "boot" in line:   # a boot entry is no part of the listing
            continue
        first = n == 0 and "path" not in line
        out.setdefault("volume" if first else line["path"], []).append(record(line) if first else line)
    return out


def owners_of(entries, path):
    """The entries whose paths cover the path most closely; else those of the whole disk."""
    near = [(max((len(p) for p in e.get("paths", []) if covers(p, path)), default=0), e) for e in entries]
    most = max((n for n, _ in near), default=0)
    return [e for n, e in near if n == most] if most else [e for e in entries if e.get("volume")]


def differences(w, g, named=False, nulls=()):
    """(field, message) of each difference of an object's line and the reader's. `field` is None for an object that one side does not have. named: an
    entry says that the object fails, which decides where the listing alone does not. nulls: the fields that have to be null."""
    if w is None or g is None:
        yield None, "missing" if w else "not on the disk"
        return
    if (fails(w) or named and (limited(w) or unread(w))) != fails(g) and (named or not unread(w)):
        yield "errors", "is an error; right is its data" if fails(g) else "no error; right is one"
    if w.get("name_raw") and "path" in g and "name_raw" not in g and g["path"].rsplit("/", 1)[-1].encode("utf-8", "surrogateescape").hex() != w["name_raw"]:
        yield "name", f"the name is given as text alone, and has the bytes {w['name_raw'][:80]}"
    for k in w.keys() & g.keys() - {"errors", "path", "nth", "content_prefix"}:   # how much comes before an error is a reader's own
        if k in nulls:
            if g[k] is not None:
                yield k, f"{k} is {str(g[k])[:80]}, and the disk has none"
            continue
        if k == "type" and "lstat" in failed(w.get("errors")):
            continue   # `other` stands for what Linux could not say
        if k == "space":
            yield from ((k, what) for what in space_differs(w, g[k]))
            continue
        raw = as_bytes(w, g, k)
        if raw and raw[0] != raw[1]:
            yield k, f"{k} has the bytes {raw[1][:80]}, not {raw[0][:80]}"
        if raw:
            continue
        if not same(w[k], g[k], k == "content") and not (g[k] is None and fails(g)):
            yield k, f"{k} is {str(g[k])[:80]}, not {str(w[k])[:80]}"


def as_bytes(w, g, k):
    """(right, the reader's) bytes in hex of a text that is not valid UTF-8: the listing has them in `<field>_raw`, and U+FFFD in the text, which is for
    display. The reader gives `<field>_raw`, or text with surrogate escapes. None: the text itself is compared."""
    if not isinstance(w[k], str) or "\ufffd" not in w[k] or w.get(k + "_raw") is None or not isinstance(g[k], str):
        return None
    return w[k + "_raw"], g.get(k + "_raw") or g[k].encode("utf-8", "surrogateescape").hex()


def space_ranges(volume):
    """The right values of a volume's space, {"used": (least, most), "free": (least, most)}, as far as the listing says them; None: it has no clear answer."""
    space, own = volume["space"], lambda key: volume.get(f"{volume['format']}:{key}")
    size, free, available = space["size"], space["free"], space.get("available", space["free"])
    if volume["format"] in ("fat", "exfat", "ntfs"):
        return {"used": (size - free, size - free), "free": (free, free)}
    if volume["format"] == "ext4":                            # with or without the reserve, and the metadata
        return {"used": (size - free, volume["bytes"] - free), "free": (available, free)}
    if volume["format"] == "refs":                            # the driver counts clusters that it promised to files as used; on the disk they are free
        promised = (own("promised_clusters") or 0) * own("cluster_size")
        return {"used": (size - free - promised, size - available), "free": (available, free + promised)}
    if volume["format"] == "xfs" and own("geometry") and own("ag_geometry"):
        shape = own("geometry")
        log = shape["logblocks"] if shape["logstart"] else 0
        if (shape["datablocks"] - log) * shape["blocksize"] == size:      # else it is that of the realtime device
            most = sum(group["freeblks"] for group in own("ag_geometry")) * shape["blocksize"]
            return {"used": (size - most, size), "free": (0, most)}
    if volume["format"] == "btrfs" and "rescue=nologreplay" in own("mount_options") and not int(own("features")["compat_ro"], 16) & ~0xF:
        return {"used": (0, size - free), "free": (0, free + own("statfs_frsize") - 1)}
    return None


def space_differs(volume, got):
    """What is wrong in the space that a reader gives, {"used", "free"} or one of them, in bytes."""
    ranges = space_ranges(volume) or {}
    return [f"{k} space is {got[k]}, and has to be {least} to {most}" for k, (least, most) in ranges.items() if k in got and not least <= got[k] <= most]


def same(want, got, some=False):
    """Equal, where null in the listing stands for what Linux did not say. some: `got` may leave keys out (`holes`, `ranges`)."""
    if isinstance(want, dict) and isinstance(got, dict):
        return (some or want.keys() == got.keys()) and all(same(v, got[k]) for k, v in want.items() if k in got)
    return want is None or want == got


# ---- files ---------------------------------------------------------------------------------------------------------------------

def sidecar(entry, folders):
    """The chunks of the view or tally with the manifest's SHA-256, from the first of the folders that has it; None when none has."""
    for folder in folders:
        path = Path(folder) / entry["file"]
        if fl.is_kept(path):
            digest = hashlib.sha256()
            for chunk in fl.kept_content(path):
                digest.update(chunk)
            if digest.hexdigest() == entry["sha256"]:
                return fl.kept_content(path)
    return None


def tallied_cases(chunks):
    """The `cases` of a tally file, which are at its top (its keys are sorted): the facts after them may be gigabytes."""
    text = b""
    for chunk in chunks:
        text += chunk
        m = re.search(rb'^ "cases": (\{\}|\{\n.*?^ \})', text, re.M | re.S)
        if m:
            return json.loads(m[1])
    return json.loads(text).get("cases") or {}


def text_of(path):
    return path.read_text(encoding="utf-8") if path.is_file() else None


def load_view(manifest, folders, keep=False):
    """The Listing of the manifest's view, or None when it names none or no folder has the file."""
    if not manifest.get("views"):
        return None
    chunks = sidecar(manifest["views"][0], folders)
    return None if chunks is None else Listing(chunks, keep)


def of_fixture(path, catalog, sidecars=(), found=None):
    """(manifest with its block, [(case, field, why)]) of the manifest file at `path`. A fixture whose view or tally is not there
    keeps the manifest it has. found: a list that gets what answers() says."""
    path = Path(path)
    slug, folder = path.name.removesuffix(".manifest.json"), path.parent
    manifest, build = fl.load_json(path), fl.load_json(folder / f"{slug}.build.json")
    folders = [folder, *sidecars]
    if not manifest.get("views"):
        if found is not None:
            found.append(("-", "unchecked", "the listing or the tally is not found"))
        return manifest, [("-", "expect", f"no view: {catalog.reader_name} has not read the disk yet")]
    view = load_view(manifest, folders, catalog.keeps_lines)
    tally = [sidecar(t, folders) for t in manifest.get("tally") or []]
    absent = [manifest["views"][0]["file"]] * (view is None) + [t["file"] for t, c in zip(manifest.get("tally") or [], tally) if c is None]
    if found is not None and absent:
        found.append(("-", "unchecked", "the listing or the tally is not found"))
    if absent:
        return manifest, [("-", "expect", f"not found with the manifest's SHA-256: {', '.join(absent)}")]
    tally = {"cases": tallied_cases(tally[0])} if tally else None
    design = catalog.folder / "designs" / f"{slug}.json"
    block, missing = derive(slug, build, view, tally, catalog, fl.load_json(design) if design.is_file() else None,
                            text_of(folder / f"{slug}.readme.md"), manifest.get("images") or ())
    if found is not None:
        found += answers(block, view)
    return {**manifest, "expect": block}, missing


dumped = fl.manifest_text


def fill(path, catalog_folder):
    """Write the block into one manifest whose files are all beside it (observe.py). Returns what could not be derived, as lines."""
    manifest, missing = of_fixture(path, open_catalog(catalog_folder))
    if text_of(Path(path)) != dumped(manifest):
        fl.atomic_write_text(Path(path), dumped(manifest))
    return [f"{case} {field}: {why}" for case, field, why in missing]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("targets", nargs="+", type=Path)
    ap.add_argument("--catalog", type=Path)
    ap.add_argument("--sidecars", nargs="+", type=Path, default=[])
    ap.add_argument("--table", type=Path)
    ap.add_argument("--out", type=Path)
    ap.add_argument("--report", type=Path)
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--one-answer", action="store_true")
    ap.add_argument("--verbose", action="store_true")
    a = ap.parse_args()
    files = [f for t in a.targets for f in (sorted(t.glob("*.manifest.json")) if t.is_dir() else [t])]
    if not files:
        raise fl.Fatal("no fixture found")
    catalogs, lines, entries, changed, wrong, open_ = {}, [], 0, 0, 0, []
    for f in files:
        folder = (a.catalog or f.resolve().parents[2] / "catalog" / f.resolve().parent.name).resolve()
        if not folder.is_dir():
            raise fl.Fatal(f"no catalog: {folder}")
        catalog = catalogs.setdefault(folder, None) or open_catalog(folder, a.table)
        catalogs[folder] = catalog
        slug = f.name.removesuffix(".manifest.json")
        manifest, missing = of_fixture(f, catalog, a.sidecars, found := [])
        open_ += [(slug, case, kind, why) for case, kind, why in found]
        entries += len(manifest.get("expect", {}).get("cases", []))
        lines += ["\t".join((slug, *m)) for m in missing]
        text, dest = dumped(manifest), a.out / f.name if a.out else f
        if fl.load_json(f) != manifest:
            changed += 1
            if a.check:
                wrong += 1
                lines.append(f"{slug}\t-\texpect\t" + ("not what the sources give" if "expect" in fl.load_json(f) else "the manifest has no block"))
        if not a.check and text_of(dest) != text:
            dest.parent.mkdir(parents=True, exist_ok=True)
            fl.atomic_write_text(dest, text)
    not_derived = len(lines) - wrong
    lines += [f"{slug}\t{case}\tanswers\t{kind}: {why}" for slug, case, kind, why in open_]
    if a.report:
        a.report.parent.mkdir(parents=True, exist_ok=True)
        fl.atomic_write_text(a.report, "".join(x + "\n" for x in lines))
    elif a.verbose:
        print("\n".join(lines))
    print(f"expect: {len(files)} fixtures, {entries} entries, {changed} blocks " + ("not as derived" if a.check else "changed") +
          f", {not_derived} fields not derived")
    kinds = collections.Counter(kind for _, _, kind in {x[:3] for x in open_})
    print(f"one answer: {kinds['several']} with several answers, {kinds['values']} lenient without exact values" + f", {kinds['unchecked']} fixtures not checked" * bool(kinds['unchecked']))
    return 1 if wrong or a.one_answer and open_ else 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (fl.Fatal, NoTool) as e:
        print(f"expect: {e}", file=sys.stderr)
        sys.exit(2)
