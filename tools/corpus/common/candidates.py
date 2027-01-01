#!/usr/bin/env python3
"""The candidates of a catalog: add rows to candidates.tsv, check it, and write it as a text for a person (record-format section 9).

Usage, from the repository root:
    python tools/corpus/common/candidates.py <fs> add FILE [...]
    python tools/corpus/common/candidates.py <fs> check [--verbose]
    python tools/corpus/common/candidates.py <fs> report

add: FILE is a TSV with a column `key` and any other columns of candidates.tsv (further columns are left out), or a .jsonl of candidate
     lines (kind enumerate: key, scenario, mistake, pointers; a line of kind `recipe` is none). A key that is there already gets the
     cells of the columns that the file has, empty ones too; but `old` only grows, and a .jsonl line changes no state, class, reason
     or `into`. A new key without a state is `open`. Nothing is written when the outcome has a problem.
check: the columns, keys, states and classes; a mistake and a class on `wanted`, a reason on `cannot-build` and `removed`; old names in
     full; `into` only on `removed`, where it leads to a case or a candidate, and on `wanted`, where it is the name of the case to come.
report: writes catalog/<fs>/not-covered.md with every cell of every row, by state and then by area: that of the case in `into`, else that
     of the old name (areas.tsv), else the one area whose word (in capitals) or structure stands in the key or the form.
Prints one line; the problems go to .corpus-work/<fs>/candidates-report.txt, or to stdout with --verbose. Exit 1 on a problem, 2 on
unreadable input. Python 3.8 or later, standard library.
"""
import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import casebook  # noqa: E402

COLUMNS = casebook.CANDIDATE_COLUMNS
OLD_NAME = re.compile(r"^[A-Z][A-Z0-9]*(?:-[A-Z0-9]+)*-\d{3,}(?:#\d+)?$")
STATES = (
    ("wanted", "To become a case", "The rule book gives these a class. The record or the image is still to be made."),
    ("cannot-build", "Cannot be built", "These would be cases, but we have no way to make the disk. The reason says what is missing."),
    ("open", "Not decided", "Nobody has judged these yet, or no class of the rule book fits them. The reason says which, where there is one."),
    ("removed", "Left out", "These were cases once, or say the same as another one. They stay here so that nobody adds them again."),
)


def fail(message):
    print(f"candidates: {message}", file=sys.stderr)
    sys.exit(2)


def names_in(cell):
    return [x for x in re.split(r"[,\s]+", cell) if x]


def file_rows(path):
    """[(row with only the columns that the file has, whether it is a candidate line)]"""
    if path.suffix == ".jsonl":
        out = []
        for r in casebook.read_lines(path):
            if r.get("kind") != "recipe":
                out.append(({"key": casebook.cell(r.get("key")), "form": casebook.cell(r.get("scenario")), "mistake": casebook.cell(r.get("mistake")),
                             "pointer": "; ".join(casebook.cell(p) for p in r.get("pointers") or [])}, True))
        return out
    text = path.read_text(encoding="utf-8-sig").splitlines()
    head = text[0].split("\t") if text else []
    if "key" not in head:
        raise ValueError(f"{path}: no column key")
    long = [n for n, x in enumerate(text, 1) if len(x.split("\t")) > len(head)]
    if long:
        raise ValueError(f"{path}: line {long[0]} has more cells than the header")
    return [({c: casebook.cell(r[c]) for c in COLUMNS if c in head}, False) for r in casebook.table(path)]


def add(folder, files):
    """(rows after adding, new ones, changed ones)"""
    rows = {r["key"]: r for r in casebook.candidates(folder)}
    new = changed = 0
    for f in files:
        seen = set()
        for given, line in file_rows(f):
            key = given["key"]
            if key in seen:
                raise ValueError(f"{f}: {key!r} is there twice")
            seen.add(key)
            before = rows.get(key)
            row = dict(before or {c: "" for c in COLUMNS})
            old = list(dict.fromkeys(names_in(row["old"]) + names_in(given.get("old", ""))))
            row.update({c: v for c, v in given.items() if v or not line})
            row["old"], row["state"] = ", ".join(old), row["state"] or "open"
            new += before is None
            changed += before is not None and row != before
            rows[key] = row
    return list(rows.values()), new, changed


def problems(folder, rows):
    cases, keys, out = casebook.cases(folder), {r["key"] for r in rows}, []
    into, seen = {r["key"]: r["into"] for r in rows}, set()
    for r in rows:
        def bad(what):
            out.append(f"{r['key'] or '(no key)'}: {what}")
        why = casebook.key_fault(r["key"])
        if why or OLD_NAME.match(r["key"]):
            bad(f"the key {why or 'is a case name'}")
        if r["key"].casefold() in seen:
            bad("the key is there twice")
        seen.add(r["key"].casefold())
        if r["state"] not in casebook.CANDIDATE_STATES:
            bad(f"state {r['state']!r} is not one of {', '.join(casebook.CANDIDATE_STATES)}")
        if r["class"] and r["class"] not in casebook.CLASSES:
            bad(f"class {r['class']!r} is not one of {', '.join(casebook.CLASSES)}")
        if not r["form"]:
            bad("no form")
        for column in {"wanted": ("class", "mistake"), "cannot-build": ("reason",), "removed": ("reason",)}.get(r["state"], ()):
            if not r[column]:
                bad(f"{r['state']} without a {column}")
        for name in names_in(r["old"]):
            if not OLD_NAME.match(name):
                bad(f"old {name!r} is no name in full, <ID> or <ID>#<number>")
        if r["into"] and r["state"] == "wanted":
            if not casebook.parse(r["into"]):
                bad(f"into {r['into']!r} is no case name")
        elif r["into"] and r["state"] != "removed":
            bad(f"{r['state']} with into")
        elif r["into"]:
            at, way = r["into"], {r["key"]}
            while at in keys and at not in way and into[at]:
                way.add(at)
                at = into[at]
            if at in way:
                bad("into leads back to itself")
            elif at not in keys and at not in cases and at not in {x["into"] for x in rows if x["state"] == "wanted"}:
                bad(f"into {at!r} is no case and no candidate")
    return out


def areas_of(folder, rows):
    """{key: area}, "" where it cannot be told"""
    table = casebook.table(Path(folder) / "areas.tsv", casebook.AREA_COLUMNS)
    known = {a["area"] for a in table}
    old = {word: a["area"] for a in table for word in [a["area"], *casebook.listed(a["old"])]}
    stands, out = casebook.standing(rows), {}

    def told(name):
        p = casebook.parse(name.split("#")[0])
        if p:
            return p[2]
        m = re.match(r"^[A-Z][A-Z0-9]*-(.+)-\d+", name)
        return old.get(m[1], "") if m else ""

    def has(text, words, flags=0):
        return bool(words) and re.search(rf"(?<!\w){re.escape(words)}(?!\w)", text, flags)

    for r in rows:
        area = next((a for a in map(told, [stands[r["key"]], *names_in(r["old"])]) if a), "")
        if not area:
            text = f"{r['key']} {r['form']}"
            hits = {a["area"] for a in table if has(text, a["area"]) or has(text, a["structure"], re.IGNORECASE)}
            area = hits.pop() if len(hits) == 1 else ""
        out[r["key"]] = area if area in known or not known else ""
    return out


def shown(text):
    """The cell as Markdown that shows it unchanged; what stands in backticks is left alone."""
    parts = re.split(r"(`[^`]*`)", text)
    return "".join(p if i % 2 else re.sub(r"([\\<*\[\]~&]|(?<!\w)_|_(?!\w))", r"\\\1", p) for i, p in enumerate(parts))


def report(fs, folder, rows):
    areas = areas_of(folder, rows)
    structure = {a["area"]: a["structure"] for a in casebook.table(Path(folder) / "areas.tsv", casebook.AREA_COLUMNS)}
    out = [f"# What the `{fs}` collection does not cover", "",
           "Every form on disk that we know of and that has no image of its own, with the reason. Written by `candidates.py report` from `candidates.tsv`: change the table,",
           "not this text. What makes a form a case, and what valid, damage, guard and check mean, is in `.claude/skills/_shared/case-rules.md`.", ""]
    count = {s: sum(r["state"] == s for r in rows) for s, _, _ in STATES}
    out += ["| Part | Forms |", "|---|---|"] + [f"| {title} | {count[s]} |" for s, title, _ in STATES] + [""]
    for state, title, intro in STATES:
        mine = [r for r in rows if r["state"] == state]
        if not mine:
            continue
        out += [f"## {title}", "", intro, ""]
        for area in sorted({areas[r["key"]] for r in mine}, key=lambda a: (a == "", a)):
            head = f"{area}: {shown(structure[area])}" if structure.get(area) else area or "Other"
            out += [f"### {head}", ""]
            for r in sorted((r for r in mine if areas[r["key"]] == area), key=lambda r: r["key"].casefold()):
                kind = f" ({casebook.CLASS_WORDS[r['class']]})" if r["class"] else ""
                out.append(f"- **{shown(r['key'])}**{kind}: {shown(r['form'])}")
                for label, column in (("Reason", "reason"), ("Mistake of a careless reader", "mistake"), ("Same as" if state == "removed" else "Name of the case", "into"),
                                      ("Old name", "old"), ("Where it comes from", "pointer")):
                    if r[column]:
                        out.append(f"  - {label}: {shown(r[column])}")
            out.append("")
    return "\n".join(out).rstrip("\n") + "\n"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("fs")
    ap.add_argument("what", choices=("add", "check", "report"))
    ap.add_argument("files", nargs="*", type=Path)
    ap.add_argument("--repo-root", default=".")
    ap.add_argument("--verbose", action="store_true")
    a = ap.parse_args()
    folder = Path(a.repo_root) / "catalog" / a.fs
    if not folder.is_dir():
        fail(f"no folder {folder}")
    if bool(a.files) != (a.what == "add"):
        fail("add needs a FILE" if a.what == "add" else f"{a.what} takes no FILE")
    path, new, changed = folder / "candidates.tsv", 0, 0
    try:
        long = [n for n, x in enumerate(path.read_text(encoding="utf-8").splitlines(), 1) if len(x.split("\t")) > len(COLUMNS)] if path.is_file() else []
        if long:
            fail(f"{path}: line {long[0]} has more cells than the header")
        rows = casebook.candidates(folder)
        if a.what == "add":
            rows, new, changed = add(folder, a.files)
        bad = problems(folder, rows)
    except (OSError, ValueError) as error:
        fail(error)
    if bad:
        where = ""
        if a.verbose:
            print("\n".join(bad))
        else:
            rep = Path(a.repo_root) / ".corpus-work" / a.fs / "candidates-report.txt"
            rep.parent.mkdir(parents=True, exist_ok=True)
            rep.write_text("\n".join(bad) + "\n", encoding="utf-8", newline="\n")
            where = f"; details in {rep}"
        print(f"{len(rows)} candidate(s), {len(bad)} problem(s){', nothing written' if a.what != 'check' else ''}{where}", file=sys.stderr)
        return 1
    if a.what == "add":
        path.write_text(casebook.table_text(COLUMNS, rows), encoding="utf-8", newline="\n")
        print(f"{new} added, {changed} changed, {len(rows)} candidate(s) now", file=sys.stderr)
    elif a.what == "report":
        (folder / "not-covered.md").write_text(report(a.fs, folder, rows), encoding="utf-8", newline="\n")
        print(f"{len(rows)} candidate(s) written to {folder / 'not-covered.md'}", file=sys.stderr)
    else:
        print(f"{len(rows)} candidate(s), 0 problems", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
