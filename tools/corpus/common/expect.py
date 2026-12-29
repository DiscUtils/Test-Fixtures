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
import fixturelib as fl  # noqa: E402

FORMS = ("value", "absent", "optional", "line")   # what a correction or a change says of its path: one of these
RESULTS = ("reads-as-valid", "error-on-access", "refuses")
UNPROVEN = ("no-reader", "judged", "gate", "nothing-differs", "no-sibling", "choice", "not-in-view", "empty-answer")
KEYS = ("id", "paths", "volume", "boot", "holds", "edit", "form", "result", "lenient", "basis", "mistake", "proven", "unproven")   # in this order
BASES = ("written", "defined", "agreed", "single")   # what the answer rests on (conventions.md section 5, the order of truth)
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
    no E2BIG or ERANGE of an attribute (`limited`)."""
    return {op: e for op, e in (errors or {}).items() if op.split(":")[0] in OPERATIONS and e not in ("ENOTSUP", "EOPNOTSUPP")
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

    @property
    def opens(self):
        return self.head.get("state") not in fl.UNOPENED and (bool(self.lines) or self.head.get("partitions:table") is not None)   # a table may have no partition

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
    """The rows of a tab separated table as dicts; [] when there is none. Quotes are plain characters."""
    if not Path(path).is_file():
        return []
    rows = [r.split("\t") for r in Path(path).read_text(encoding="utf-8").split("\n") if r.strip() and not r.startswith("# ")]
    header = header or rows.pop(0)
    return [dict(zip(header, r + [""] * (len(header) - len(r)))) for r in rows]


def records(path):
    """{id: record} of a .jsonl file of the catalog."""
    if not Path(path).is_file():
        return {}
    return {r["id"]: r for r in map(json.loads, split_lines([Path(path).read_bytes()]))}


class Catalog:
    """What every format has. A format with proofs has a subclass, whose proof(slug, case, design, shows) gives True, or a word of UNPROVEN."""
    fs = None
    keeps_lines = False      # whether of_disk() needs the listing's lines
    proof_of_right = False   # whether the wrong readers were compared with the right answer: a correction or a lenient answer then takes nothing from the proof

    def __init__(self, folder, hand=None):
        self.folder = Path(folder)
        self.rules = {r["id"]: r.get("rule", "") for r in table(self.folder / "case-rules.tsv")}
        self.checklist = {r["id"]: r for r in table(self.folder / "checklist.tsv")}
        self.cases = records(self.folder / "cases.jsonl")
        self.breaks = records(self.folder / "invariants.jsonl")
        self.not_compared = [(r.get("when") or "", skipped(r)) for r in table(self.folder / "not-compared.tsv")]
        self.hand = collections.defaultdict(list)
        for r in table(hand or self.folder / "expect.tsv"):
            self.hand[r["fixture"], r["case"]].append((r["key"], r["value"]))
        self.load()

    def load(self):
        pass

    def of_disk(self, slug, images, aimed, view):
        """({(slug, case): [(key, value)]} as rows of expect.tsv that the format's own reading of the disk gives, [(case, field, why)] of what it
        could not give). images: the manifest's. A row of expect.tsv stands above such a row."""
        return {}, []

    def tsv(self, name, *keys):
        """{key columns: [rows]} of one of the catalog's tables."""
        out = collections.defaultdict(list)
        for r in table(self.folder / f"{name}.tsv"):
            out[tuple(r[k] for k in keys) if len(keys) > 1 else r[keys[0]]].append(r)
        return out

    def short(self, case):
        return case.removeprefix(self.folder.name.upper() + "-")

    def break_name(self, slug, case):
        """The name of a break in the tables of what it shows: DATA-001-b<N> for SQUASHFS-INV-DATA-001."""
        m = re.search(r"-b(\d+)$", slug)
        return f"{self.short(case).removeprefix('INV-')}-b{m[1] if m else 0}"

    def words(self, case):
        """The record's words for a reader."""
        said = ((self.breaks.get(case) or self.cases.get(case) or {}).get("expected") or {}).get("reader") or []
        return {r.get("action") for r in ([said] if isinstance(said, dict) else said) if isinstance(r, dict)}

    def checker(self, case):
        """The record's word for the checker on a valid form, or None."""
        word = ((self.cases.get(case) or {}).get("expected") or {}).get("checker")
        return word if isinstance(word, str) and word != "unobserved" else None

    def edit(self, slug, case, design, readme):
        """The exact edit of a break, or None."""
        m = re.search(r"^The break: (.+?)(?=\n\s*\n|\Z)", readme or "", re.M | re.S)
        if m:
            return one_line(m[1])
        purpose = design.get("purpose") or ""
        rule = (self.breaks.get(case) or {}).get("rule", "")
        for start in (f"Break of {case} ({rule}): ", f"Break of {case}: "):
            if purpose.startswith(start):
                return one_line(purpose[len(start):])
        steps = [s["argv"] for s in design.get("steps") or [] if case in (s.get("case") or []) and s.get("where") == "host"]
        said = "; ".join(" ".join(a for a in argv[1:] if a not in ("$IMG", "--", "mark")) for argv in steps if argv[1:] != ["$IMG", "mark"])
        if ".debugfs" in said and purpose:   # a script's name is no edit: the design says in words what it does
            return one_line(re.sub(rf"^Break of {case}\b[,:]? *", "", purpose))
        return one_line(said) or None

    def proof(self, slug, case, design, shows):
        return "no-reader"

    def strict(self, slug, case, shows):
        """Whether the mistake is that the reader refuses."""
        return bool(re.match(r"(refuses|rejects)\b", shows))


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
        ("plain form", "nothing-differs"), ("right data", "nothing-differs"), ("not visible", "not-in-view"), ("silent", "empty-answer"),
        ("nothing there", "empty-answer"), ("does not end", "empty-answer"), ("implausible reader", "no-reader"), ("none", "no-reader"))


def of_kind(kind):
    """A proof kind of the catalogs' tables as True or a word of UNPROVEN; None for one that is not known."""
    return next((v for k, v in KIND if kind.strip().lower().startswith(k)), None) if kind.strip() else "no-reader"


def best(found):
    """One answer for several mistakes of a case: proven when one of them is."""
    found = [f for f in found if f is not None]
    return True if True in found else found[0] if found else None


class Fat(Catalog):
    def load(self):
        self.plan = self.tsv("fixture-plan", "id", "image")

    def rows(self, slug, case):
        n = re.search(r"-b\d+$", slug)
        return self.plan.get((case, slug)) or self.plan.get((case + n[0] if n else case, slug)) or []

    def proof(self, slug, case, design, shows):
        found = []
        for r in self.rows(slug, case):
            if r["proof"] == "volume numbers":
                found.append("not-in-view" if all(m.startswith("dirty") for m in r["mistakes"].split()) else True)
            else:
                found.append(of_kind(r["proof"]))
        return best(found) if found else "no-reader"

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
        said = self.of_case(slug, case)
        seen = [(r["reader"], self.KINDS.get(r["verdict"])) for r in self.on_image.get((slug, case), []) if r["reader"] != "-"]
        if said in ("judged", "choice") or not seen:
            return said
        if case not in self.breaks:
            seen = [(r, "no-sibling" if k is True and not self.sibling(case, r) else k) for r, k in seen]
        return best([k for _, k in sorted(seen, key=lambda x: x[1] == "nothing-differs")])

    def sibling(self, case, reader):
        row = self.siblings.get((self.short(case), reader))
        return bool(row) and not row[0]["agrees with the right one on"].startswith("NO SIBLING")

    def of_case(self, slug, case):
        if case in self.breaks:
            r = (self.broken.get(self.break_name(slug, case)) or [{}])[0]
            return True if r.get("reader") else "judged" if r.get("shows", "judged").startswith("judged") else "no-reader"
        r = (self.shows.get(self.short(case)) or [{}])[0]
        if not r.get("reader"):
            kind, shows = r.get("no-reader", ""), r.get("shows", "")
            if kind == "right data" and "is right too" in shows:
                return "choice"
            return "no-reader" if kind == "plain form" and re.search(r"\breads (none|no)\b", shows) else of_kind(kind)
        return True if any(self.sibling(case, x) for x in r["reader"].split(",")) else "no-sibling"


class Udf(Catalog):
    def load(self):
        self.shows, self.broken = self.tsv("case-shows", "case"), self.tsv("break-shows", "break")

    def proof(self, slug, case, design, shows):
        if case in self.breaks:
            r = (self.broken.get(self.break_name(slug, case)) or [{}])[0]
            mark = r.get("mark", "")
            if mark.startswith(("choice", "judged")):
                return re.match(r"[a-z]+", mark)[0]
        else:
            r = (self.shows.get(self.short(case)) or [{}])[0]
        return True if r.get("reader") else "no-reader"

    def strict(self, slug, case, shows):
        return (self.broken.get(self.break_name(slug, case)) or [{}])[0].get("mark", "").startswith("too-strict") or super().strict(slug, case, shows)


class Lvm(Catalog):
    def load(self):
        self.forms = self.tsv("break-forms", "slug")

    def proof(self, slug, case, design, shows):
        for r in self.forms.get(slug, []):
            return of_kind(r["proof"])
        return True if (design.get("wrong") or {}).get(case) else "no-reader"   # `unchecked` is a reader too, without the check that the break needs

    def edit(self, slug, case, design, readme):
        said = super().edit(slug, case, design, readme)
        if said and "py:" in said:   # a program: the record has the same edit in words
            forms = (self.breaks.get(case) or {}).get("break") or []
            forms = [forms] if isinstance(forms, dict) else forms
            n = int((self.forms.get(slug) or [{}])[0].get("n") or 0)
            if n < len(forms) and forms[n].get("edits"):
                return one_line("; ".join(f"{e['structure']}: {e['field']} = {e['value']}" for e in forms[n]["edits"]))
        return said and re.sub(r"^(\$IMG\d*\s+)+(-- )?", "", said)   # the disk files of the edit's command


class Xfs(Catalog):
    READERS = ("without it", "without the structure's", "without any", "other ways")

    def load(self):
        self.kinds = self.tsv("proof-kinds", "image", "case")
        self.table = {k: r[0] for k, r in self.tsv("break-table", "break").items()}

    def row(self, slug, case):
        """The break's row in the table of what the wrong readers did: ATTR-010-1 for xfs-4k-inv-attr-010-1."""
        m = re.search(r"-(\d+)$", slug)
        return self.table.get(f"{self.short(case).removeprefix('INV-')}-{m[1] if m else 0}", {})

    def strict(self, slug, case, shows):
        return self.row(slug, case).get("verdict") == "too strict" or super().strict(slug, case, shows)

    def proof(self, slug, case, design, shows):
        if case not in self.breaks:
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
        row = self.row(slug, case)   # a line in a person's words: what the readers did is in the table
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

    def strict(self, slug, case, shows):
        rows = self.kinds.get((slug, case))
        return bool(rows) and all(r["kind"] == "too strict" for r in rows)


class Btrfs(ByKinds):
    """Where linux-differs.tsv says that Linux is wrong, expect.tsv has the right answer."""
    fs = "btrfs"


class Iso9660(ByKinds):
    """Where linux-differs.tsv says that Linux is wrong, expect.tsv has the right answer. A fault of the boot catalog is no fault of the listing:
    a row of expect.tsv says it with the key `boot`."""
    fs = "iso9660"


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
        self.differs = self.tsv("linux-differs", "image")

    def reader(self):
        """The module exfatread.py of the catalog's checkout; None where it has none."""
        file = self.folder.resolve().parents[1] / ".claude" / "skills" / "corpus-exfat" / "scripts" / "exfatread.py"
        if not file.is_file():
            return None
        spec = importlib.util.spec_from_file_location("exfatread", file)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module

    def of_disk(self, slug, images, aimed, view):
        said = [r["difference"] for r in self.differs.get(slug, []) if r.get("right") == "the reader"]
        if not said or not aimed:
            return {}, []
        lacks = lambda why: ({}, [("-", "right", one_line(why))])  # noqa: E731
        ex = self.reader()
        if ex is None:
            return lacks("linux-differs.tsv has the right reader right, and there is no exfatread.py")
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
                    return self.rows(slug, aimed, view, ex, ex.Reader(vol), said)
                finally:
                    del vol   # it holds the file open
            except (OSError, LookupError, ValueError, struct.error, subprocess.CalledProcessError, fl.Fatal, ex.Fault) as e:
                return lacks(f"the right reader did not read the image: {type(e).__name__}: {e}")

    def rows(self, slug, aimed, view, ex, r, said):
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
                    lacks.append(("-", "right", one_line(f"linux-differs.tsv is behind the view or the reader: {text}")))
                continue
            found = self.about(ex, r, view, text) if not r.why else None
            if found is None:
                lacks.append(("-", "right", one_line(f"a difference that the adapter cannot turn into a correction: {text}")))
            else:
                right += found
        by_case = collections.defaultdict(list)
        for x in right:
            case = next((c for c in aimed if covers(f"/cases/{c}", x["path"])), aimed[0])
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
    The status word of an Apple map is in the answers of the cases that are about it (STATUS); no reader of the listing shows it."""
    fs = "partitions"
    keeps_lines, proof_of_right = True, True   # its wrong readers are compared with the design's list, and not with Linux's
    FIELDS = {"start": "partitions:start", "length": "size", "type": "partitions:type", "partitions:name": "partitions:name", "partitions:id": "partitions:id",
              "partitions:flags": "partitions:flags"}
    STATUS = ("PARTITIONS-APM-014", "PARTITIONS-APM-015")

    def load(self):
        super().load()
        self.differs = self.tsv("linux-differs", "image")

    def of_disk(self, slug, images, aimed, view):
        file = self.folder / "designs" / f"{slug}.json"
        if not aimed or not file.is_file():
            return {}, []
        design = fl.load_json(file)
        listing, hand = design.get("listing") or {}, [r for case in aimed for r in self.hand.get((slug, case), [])]
        if not listing or not images:
            return {}, []
        table, apple = design["table"], design["table"] == "apm" and not set(aimed) & set(self.STATUS)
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
                        lacks.append(("-", "right", f"{path}: Linux gives {field}, and neither the design nor `not_compared` says anything of it"))
                if (has.get("partitions:start"), has.get("size")) != (want["start"], want.get("length")):
                    right = self.content(raw, want)
                    (fixes if right else leave).append({"path": path, "field": "content", **({"value": right} if right else {})})
        except (OSError, LookupError, ValueError, struct.error, subprocess.CalledProcessError, fl.Fatal) as e:
            return {}, [("-", "right", one_line(f"the image was not read: {type(e).__name__}: {e}"))]
        finally:
            raw.close()
        if bool(fixes) != bool(self.differs.get(slug)):
            lacks.append(("-", "right", "Linux's list is not the design's, and linux-differs.tsv has no row" if fixes else "linux-differs.tsv has a row, and Linux's list is the design's"))
        written, fixes = bool(fixes), fixes + plain
        rows, first = collections.defaultdict(list), next((c for c in aimed if c in self.breaks), aimed[0])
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


ADAPTERS = {"fat": Fat, "squashfs": Squashfs, "udf": Udf, "lvm": Lvm, "xfs": Xfs, "exfat": Exfat, "btrfs": Btrfs, "iso9660": Iso9660, "partitions": Partitions}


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


def where(case, at, listing, broken, words=(), marker=False):
    """(paths or None for the whole disk, result) of one case in the listing. words: the record's, which say of a break whether an object
    that Linux did not read, or whose attributes it did not get, is one that fails. marker: an empty folder of the case only marks that the
    disk has it: the form is in the volume's own structures, or in the object that the tally names."""
    if not listing.opens:
        return None, "refuses"
    folder = f"/cases/{case}"
    own = folder if folder in listing.lines else re.sub(r"#\d+$", "", at or "")
    if marker and own == folder and len(listing.below(folder)) == 1:
        own = re.sub(r"#\d+$", "", at or "")
        own = None if own == folder else own
    own = own if own in listing.lines and own != "/" else None
    bad = {p for p in listing.fails if own and covers(own, p)} or (listing.fails if broken else None)
    if broken and not bad and set(words) & {"error-on-access", "refuses"} and "not-detected" not in words:
        bad = listing.limited | listing.unread
    if bad:
        return top_paths(bad), "error-on-access"
    return [own] if own else None, "reads-as-valid"


def derive(slug, build, view, tally, catalog, design=None, readme=None, images=()):
    """(block, [(case, field, why)] of what was not derived). view: the Listing. images: the manifest's."""
    design, missing, entries = design or {}, [], []
    aimed = sorted(fl.aimed_cases(build))
    own, lacked = catalog.of_disk(slug, images, aimed, view)
    missing += lacked
    rows_of = collections.defaultdict(list)   # the format's own reading, then expect.tsv over it
    for source in (own, catalog.hand):
        for k, rows in source.items():
            rows_of[k] += rows
    for case in aimed:
        lack = lambda field, why: missing.append((case, field, one_line(why)))  # noqa: E731
        broken = case in catalog.breaks or "-INV-" in case
        e = {"id": case}
        at = ((tally or {}).get("cases") or {}).get(case, {}).get("at")
        if at is None:
            lack("paths", "the tally has no entry for it")
        words = catalog.words(case)
        paths, result = where(case, at, view, broken, words, not broken and catalog.folder.name == "ext4")
        e.update({"paths": paths} if paths else {"volume": True})
        e["result"] = result
        if broken:
            edit = catalog.edit(slug, case, design, readme)
            if edit and len(edit) <= LONGEST_EDIT:
                e["edit"] = edit
                named = [p for p in dict.fromkeys(x.rstrip(".,;:") for x in re.findall(r"/[A-Za-z][\w./-]*", edit)) if p in view.lines]
                if not paths and result == "reads-as-valid" and named and catalog.folder.name == "ext4":
                    e = {"id": case, "paths": named, **{k: v for k, v in e.items() if k not in ("id", "volume")}}   # the edit says which object it changed
            else:
                lack("edit", "longer than %d characters" % LONGEST_EDIT if edit else "neither the design nor the readme has it")
        elif catalog.rules.get(case, "-") not in ("-", ""):
            e["holds"] = catalog.rules[case]
        elif (catalog.checklist.get(case) or {}).get("form"):
            e["form"] = one_line(catalog.checklist[case]["form"])
        else:
            lack("form", "no case rule, and no form in the checklist")
        shows = one_line((design.get("shows") or {}).get(case) or "")
        if shows:
            e["mistake"] = shows
        else:
            lack("mistake", "the design has no `shows` line")
        proof = catalog.proof(slug, case, design, shows)
        if proof is None:
            lack("proven", "the proof kind of the catalog's table is not known")
        else:
            e["proven"] = proof is True
            if proof is not True:
                e["unproven"] = proof
        hand = [*own.get((slug, case), []), *catalog.hand.get(("*", case), []), *catalog.hand.get((slug, case), [])]
        if not broken and result != "reads-as-valid" and not catalog.checker(case) and not re.search(r"\bright\b[^.;]* is (a refusal|to refuse|an error)", shows) \
                and not any(k in ("result", "lenient", "basis") for k, _ in hand):
            lack("result", f"a valid form, and Linux's answer is {result}: no source says whether that is right")
        if broken and result == "error-on-access" and words and not words & {"error-on-access", "refuses", "crashes", "hangs", "goes-read-only"} \
                and not any(k == "result" for k, _ in hand):
            lack("result", f"the listing has errors and the record says {', '.join(sorted(map(str, words)))}")
        seen_as = e["result"]
        for key, value in hand:
            if key in WHOLE:
                continue
            missing = [m for m in missing if m[:2] != (case, key)]
            override(e, key, value)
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
    changed = [x["path"] for x in block.get("right", [])] + [x["path"] for x in block.get("not_compared", []) if x["case"] not in aimed and "path" in x]
    everywhere = [x for when, x in catalog.not_compared if holds_when(when, view.head)]
    if everywhere or "not_compared" in block:
        block["not_compared"] = [*everywhere, *block.get("not_compared", [])]
    for e in entries:   # its wrong reader was compared with Linux's listing, and not with what is right here
        at = e.get("paths", ["/"])
        if not catalog.proof_of_right and e.get("proven") and (wrong or any(q == "volume" or covers(p, q) or covers(q, p) for p in at for q in changed)) \
                and not any(k == "proven" for f in ("*", slug) for k, _ in catalog.hand.get((f, e["id"]), [])):
            e.update(proven=False, unproven="no-reader")
    return {**{k: block[k] for k in ("open", "linux", "right", "not_compared") if k in block}, "cases": entries}, missing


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
        if e["result"] == "error-on-access" and "paths" not in e and "boot" not in e and all(any(covers(p, f) for p in faulty) for f in view.fails):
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
            if p not in view.lines and p not in fixed and not (p == "volume" and "lenient" in e):
                add("expect-path", f"{i}: {p} is not in the view")
        if e["result"] == "error-on-access" and "boot" not in e and not ("lenient" in e and "paths" in e) and not any(covers(p, f) for p in at for f in fixed | view.fails | view.limited | view.unread):
            add("expect-result", f"{i}: error-on-access, and the view has no error there")
    return out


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
        if not gone & {(path, None), (path, seen[path])}:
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


def judge(block, want, got, strict=False):
    """The reference of the comparison that a test does (docs/using-the-sets.md): [(case id or None, message)], [] when the reader is
    right. want: the view's lines, first line included. got: None when the reader refused the volume, else its lines in the same form;
    a field that it leaves out is one that it does not report, and is not compared. strict: a `lenient` answer does not count."""
    entries = block["cases"]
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
    that the fewest differences are left. A row with `below` is about all names below its folder."""
    rows = [x for x in block.get("not_compared", []) if isinstance(x, dict) and x["field"] == "name"]
    for x in sorted((x for x in rows if x.get("below")), key=lambda x: len(x["path"])):
        got = any_tree(block, x["path"], want, got)
    unnamed = [x["path"] for x in rows if not x.get("below")]
    up = lambda path: path.rsplit("/", 1)[0]  # noqa: E731
    for folder in sorted({up(p) for p in unnamed}, key=len):
        paths = sorted(p for p in set(unnamed) if up(p) == folder and p in want and p not in got)
        others = [p for p in got if p not in ("volume", "/") and up(p) == folder and p not in want]
        others = [*others, *[None] * (len(paths) - len(others))]
        if not paths:
            continue
        far = lambda pairs: sum(1 if o is None else len(list(differences(want[p][0], got[o][0]))) for p, o in pairs)  # noqa: E731
        ways = (tuple(zip(paths, way)) for way in (itertools.permutations(others, len(paths)) if len(others) <= 6 else [others]))
        new = {o: p for p, o in min(ways, key=far) if o is not None}
        got = {next((n + path[len(o):] for o, n in new.items() if covers(o, path)), path): lines for path, lines in got.items()}
    return got


def any_tree(block, top, want, got):
    """The reader's objects, those below the folder `top` under the listing's paths: the same tree, whatever the names. In each folder an object is
    paired by its name, else with one that has the same tree below it, else with an equal one, else with the one that differs least."""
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
        for w_key, g_key in (trees, own, ({}, {})):
            alike = collections.defaultdict(list)
            for p in right.values():
                alike[g_key.get(p)].append(p)
            for name, p in list(left.items()):
                best, least = None, None
                for q in alike[w_key.get(p)][:200]:   # of so many equal ones the first is as good
                    far = sum(not left_out(block, p, k, inside[0][p]) for k, _ in differences(inside[0][p], inside[1][q]))
                    if least is None or far < least:
                        best, least = q, far
                    if not far:
                        break
                if best and not (least and w_key is trees[0]):
                    alike[w_key.get(p)].remove(best)
                    del left[name], right[best.rsplit("/", 1)[1]]
                    pairs.append((p, best))
        pairs += [(folder.rstrip("/") + "/" + name, q) for name, q in right.items()]
        out.update((p, got[q]) for p, q in pairs)
        todo += pairs
    seen = {id(lines) for lines in out.values()}
    return {**out, **{p: lines for p, lines in got.items() if id(lines) not in seen}}   # what is in a folder that the reader does not list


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
    for k in w.keys() & g.keys() - {"errors", "path", "nth", "content_prefix"}:   # how much comes before an error is a reader's own
        if k in nulls:
            if g[k] is not None:
                yield k, f"{k} is {str(g[k])[:80]}, and the disk has none"
            continue
        if k == "type" and "lstat" in failed(w.get("errors")):
            continue   # `other` stands for what Linux could not say
        if not same(w[k], g[k], k == "content") and not (g[k] is None and fails(g)):
            yield k, f"{k} is {str(g[k])[:80]}, not {str(w[k])[:80]}"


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
        return manifest, [("-", "expect", "no view: Linux has not read the disk yet")]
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
