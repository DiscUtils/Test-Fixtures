"""The catalog of record format 6, for the scripts: records, classes, names, limits. No command of its own.

What a case is stands in .claude/skills/_shared/case-rules.md, the fields in record-format.md.
"""
import json
import re
from pathlib import Path

CLASSES = ("VAL", "DMG", "GRD", "CHK")
CLASS_WORDS = {"VAL": "valid", "DMG": "damage", "GRD": "guard", "CHK": "check"}
CASE_NAME = re.compile(r"^([A-Z][A-Z0-9]*)-(VAL|DMG|GRD|CHK)-([A-Z][A-Z0-9]*)-([0-9]{3})$")
CAUSES = ("a", "b", "c", "d", "e")
GUARD_KINDS = ("loop", "outside", "zero", "past", "escape", "seen")
BOUNDED = ("outside", "past")           # the guard kinds that have a bound
BOUNDS = ("container", "volume", "wrap")
CHECK_KINDS = ("magic", "unknown", "checksum")
RESULTS = ("reads-as-valid", "error-on-access", "refuses")
BASES = ("written", "defined", "agreed")
CANDIDATE_COLUMNS = ("key", "state", "class", "form", "mistake", "pointer", "reason", "old", "into")
CANDIDATE_STATES = ("open", "wanted", "cannot-build", "removed")
CLASS_COLUMNS = CANDIDATE_COLUMNS + ("cause", "cause_key", "guard", "structure", "bound", "check", "sure")      # classes.tsv of the judges
LINE_KINDS = ("candidate", "recipe")
MAP_COLUMNS = ("list", "key", "cases", "not_relevant_reason")
VARIATION_COLUMNS = ("object", "dimension", "class", "kind", "basis", "ids")
GAP_COLUMNS = ("id", "field", "note")
AREA_COLUMNS = ("area", "old", "structure")
NAME_COLUMNS = ("old", "number", "new", "old_image", "new_image", "reason")
READER_COLUMNS = ("case", "image", "reader", "version", "origin", "role", "result", "shows", "seconds", "memory_mb", "run")
OUTSIDE = ("system", "tool")            # the origins that count for the proof
LIMIT_SECONDS, LIMIT_SECONDS_PER_BYTE, LIMIT_MEMORY_MB = 10, 1 / (100 << 20), 256   # fixture.md section 3


def parse(name):
    """(target, class, area, number) of a case name, or None."""
    m = CASE_NAME.match(name or "")
    return (m[1], m[2], m[3], int(m[4])) if m else None


def class_of(name):
    p = parse(name)
    return p[1] if p else None


def is_broken(name):
    """Whether the name is that of a case with a broken image; an older name (no class word) is an error, since it does not say."""
    c = class_of(name)
    if c is None:
        raise ValueError(f"{name} is no case name TARGET-CLASS-AREA-NNN")
    return c != "VAL"


def cases(folder):
    """{ID: record} of catalog/<fs>/cases.jsonl, in the order of the file."""
    p = Path(folder) / "cases.jsonl"
    rows = [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines() if x.strip()] if p.is_file() else []
    return {r["id"]: r for r in rows}


def table(path, columns=None):
    """The rows of a TSV as dicts; [] when there is no file. With `columns` the header must be those."""
    p = Path(path)
    if not p.is_file():
        return []
    rows = [x.split("\t") for x in p.read_text(encoding="utf-8").splitlines() if x.strip()]
    if not rows:
        return []
    head = rows[0]
    if columns and tuple(head) != tuple(columns):
        raise ValueError(f"{p}: columns are {' '.join(head)}, not {' '.join(columns)}")
    return [dict(zip(head, r + [""] * (len(head) - len(r)))) for r in rows[1:]]


def cell(x):
    return " ".join(str(x if x is not None else "").split())


def table_text(columns, rows):
    return "\t".join(columns) + "\n" + "".join("\t".join(cell(r.get(c)) for c in columns) + "\n" for r in rows)


def candidates(folder):
    return table(Path(folder) / "candidates.tsv", CANDIDATE_COLUMNS)


def key_fault(key):
    """Why the text cannot be a candidate's key, or None. Keys stand beside case names in lists with commas."""
    if not key or key != cell(key) or "," in key:
        return "is empty, or has a comma or stray blanks"
    return "is a case name" if CASE_NAME.match(key) else None


def line_faults(line):
    """What is wrong with a candidate line of a unit (corpus-unit, kinds/enumerate.md), as a list of words."""
    kind = line.get("kind")
    out = [f"no {k}" for k in ("id", "area", "scenario") if not cell(line.get(k))]
    out += [f"its key {why}"] if (why := key_fault(line.get("key") or "")) else []
    out += [] if kind in LINE_KINDS else [f"kind {kind!r}"]
    out += ["no mistake"] if kind != "recipe" and not cell(line.get("mistake")) else []
    return out


def read_lines(path):
    """The objects of a JSONL file."""
    out = []
    for n, x in enumerate(Path(path).read_text(encoding="utf-8").splitlines(), 1):
        if x.strip():
            try:
                out.append(json.loads(x))
            except ValueError as e:
                raise ValueError(f"{path}:{n}: not JSON ({e})")
    return out


def lines_by_key(paths):
    """{key: candidate line} of files, or of folders with a merged.jsonl or stubs.jsonl; ValueError names the lines that are at fault"""
    out, bad = {}, []
    for p in map(Path, paths):
        if p.is_dir():
            p = next((p / n for n in ("merged.jsonl", "stubs.jsonl") if (p / n).is_file()), p / "merged.jsonl")
        for r in read_lines(p):
            faults = line_faults(r) + (["its key is used twice"] if r.get("key") in out else [])
            bad += [f"{p}: {r.get('id')}: {', '.join(faults)}"] if faults else []
            out[r.get("key")] = r
    if bad:
        raise ValueError(f"{len(bad)} problem(s): {'; '.join(bad[:8])}")
    return out


def standing(rows):
    """{key: what stands for it} of candidate rows: the case or key in `into`, followed to its end, else the key itself."""
    into, out = {r["key"]: r["into"] for r in rows}, {}
    for key in into:
        at, seen = key, set()
        while into.get(at) and at not in seen:
            seen.add(at)
            at = into[at]
        out[key] = at
    return out


def listed(text):
    """The case names and candidate keys of a cell, which commas separate."""
    return [x.strip() for x in text.split(",") if x.strip()]


def swap(text, new):
    """A cell with the names replaced that `new` has, each once."""
    old = listed(text)
    return ",".join(dict.fromkeys(new.get(x, x) for x in old)) if any(x in new for x in old) else text


def rename_in_tables(folder, new):
    """Replaces names in variation.tsv, map.tsv and ledger.jsonl of the catalog; returns how many rows changed."""
    n = 0
    for file, columns, col in (("variation.tsv", VARIATION_COLUMNS, "ids"), ("map.tsv", MAP_COLUMNS, "cases")):
        p = Path(folder) / file
        rows = table(p, columns)
        changed = 0
        for r in rows:
            text = swap(r[col], new)
            changed += text != r[col]
            if text != r[col] and r.get("kind") in ("case", "candidate"):
                r["kind"] = "case" if any(CASE_NAME.match(x) for x in listed(text)) else "candidate"
            r[col] = text
        if changed:
            p.write_text(table_text(columns, rows), encoding="utf-8", newline="\n")
        n += changed
    p = Path(folder) / "ledger.jsonl"
    if p.is_file():
        rows = read_lines(p)
        hit = [r for r in rows if any(x in new for x in r.get("cases") or [])]
        for r in hit:
            r["cases"] = list(dict.fromkeys(new.get(x, x) for x in r["cases"]))
        if hit:
            p.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8", newline="\n")
        n += len(hit)
    return n


def names(folder):
    return table(Path(folder) / "names.tsv", NAME_COLUMNS)


def folders(folder, case, rows=None):
    """The names that a case's folders under /cases may have on a disk: its own, then every older name that became it, without repeats."""
    rows = names(folder) if rows is None else rows
    return list(dict.fromkeys([case] + [r["old"] for r in rows if r["new"] == case]))


def new_names(folder, old, rows=None):
    """The cases that an older name became; several when it had several broken images, none when it was removed."""
    rows = names(folder) if rows is None else rows
    return list(dict.fromkeys(r["new"] for r in rows if r["old"] == old and r["new"] not in ("", "-")))


def limit(record, image_bytes):
    """{"seconds", "memory_mb"} that a right reader has for the image; image_bytes is the size of the stored file."""
    own = ((record or {}).get("expected") or {}).get("limit") or {}
    return {"seconds": own.get("seconds", LIMIT_SECONDS + int(image_bytes * LIMIT_SECONDS_PER_BYTE)), "memory_mb": own.get("memory_mb", LIMIT_MEMORY_MB)}
