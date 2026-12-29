#!/usr/bin/env python3
"""The case rules of a catalog that need a look: a rule that holds where the form is not would count a failed edit as held.

Usage:
    rule-check.py FS [--plain FILE|FOLDER ...] [--make-plain] [--all] [--no-forms]

It reads catalog/<fs>/ (case-rules.tsv, cases.jsonl, invariants.jsonl, designs/) and the tallies and build logs in images/<fs>/, and
prints one line per finding, tab-separated: `check`, `id`, what was found. The checks:

  held-before a case whose rule holds on the disk its own build saw before its edit, on its own subject when it has one: an error.
              build.py keeps those facts in .corpus-work/<fs>/base/<slug>.json, and stops on such a case itself.
  plain       a case made by an edit whose rule holds on another volume nobody edited: an error. The volumes are the --plain files:
              facts files (tally.py image --out), tallies (without the cases their build aims at) or images; --make-plain makes and
              tallies those the plug-in's plain_volumes names (WSL, as root).
  elsewhere   an aimed case held by another object and not by its own (tally.py elsewhere): an error. The last line says of how many
              tallies this was not checked, because nothing says which objects are a case's own.
  not-aimed   a case held by an image that does not aim at it, when the catalog expects a reader word other than reads-as-valid of it
              or an edit makes it. The other cases are only counted; --all lists them too, after these.
  always      a rule with an OR whose alternatives are all there is (`X | !X`, also beside a condition they share).
  or-no-note  a rule with an OR and no `partial` in its note: one of the forms is enough, and nobody says so.
  unbuilt     a form nobody builds: an alternative of a rule with an OR that holds in no image, over all tallies; one line for a case that no
              image holds in any form. An image is looked at when its tally says it holds the case (tally.py rematch after a rule changes).
              It reads the facts of most tallies (minutes for hundreds of them); --no-forms leaves it out.
  same-rule   cases with one and the same rule.
  no-rule     a live case or invariant without a line in case-rules.tsv.
  stale       a line of rule-ok.tsv that accepts nothing any more (only for a check that ran).

An edit is a host step of a design that names the case, or, for a case in no design, a first build route by `field-edit`.
catalog/<fs>/rule-ok.tsv (`check id reason`) holds the findings a person accepts; they are counted and not printed.
A `checksum` line there is for tally.py checksums.

The last line counts. Exit 0 without an error, 1 with one (held-before, plain, elsewhere), 2 when it could not run. Python 3.9+, standard library."""
import argparse
import json
import re
import subprocess
import sys
import tempfile
from collections import defaultdict
from itertools import product
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fixturelib as fl  # noqa: E402
import tally as tl  # noqa: E402

CHECKS = ("held-before", "plain", "elsewhere", "not-aimed", "always", "or-no-note", "unbuilt", "same-rule", "no-rule")
ERRORS = CHECKS[:3]
DEAD = ("retired", "not-relevant")
OPPOSITE = {"!=": "=", "<": ">=", "<=": ">"}   # each written as the negation of the other


# ---- the rules by themselves -------------------------------------------------------------------------------------------------------

def literal(atom):
    """(name and comparison, negated) of an atom: `a<5` and `a>=5` are one comparison, once negated. (An absent fact fails both;
    a rule that is always true but for the absent fact needs the same look.)"""
    neg, name, op, val = atom
    if op in OPPOSITE:
        neg, op = not neg, OPPOSITE[op]
    return (name, op, val and val.lower()), neg


def covers_all(alts):
    """The atoms every alternative shares when the rest of an OR is always true, else None."""
    sets = [frozenset(map(literal, a)) for a in alts]
    shared = frozenset.intersection(*sets)
    rest = [s - shared for s in sets]
    names = sorted({x for s in rest for x, _ in s}, key=str)
    if len(alts) < 2 or len(names) > 12:
        return None
    for row in product((True, False), repeat=len(names)):
        value = dict(zip(names, row))
        if not any(all(value[x] != neg for x, neg in s) for s in rest):
            return None
    return shared


def text_of(x):
    (name, op, val), neg = x
    return ("!" if neg else "") + name + (op + val if op else "")


def rule_findings(rules):
    same = defaultdict(list)
    for cid, (rule, note) in sorted(rules.items()):
        if rule == "-":
            continue
        try:
            alts = tl.parse(rule)
        except ValueError:
            continue   # tally.py check-rules reports it
        shared = covers_all(alts)
        if shared is not None:
            yield "always", cid, f"the alternatives cover everything{' but ' + ' & '.join(sorted(map(text_of, shared))) if shared else ''}: {rule}"
        if len(alts) > 1 and "partial" not in note.lower():
            yield "or-no-note", cid, rule
        same[frozenset(frozenset(map(literal, a)) for a in alts)].append(cid)
    for ids in same.values():
        if len(ids) > 1:
            yield "same-rule", ids[0], f"{', '.join(ids[1:])}: {rules[ids[0]][0]}"


# ---- the catalog -------------------------------------------------------------------------------------------------------------------

def load_records(catalog):
    out = {}
    for name in ("cases.jsonl", "invariants.jsonl"):
        p = catalog / name
        for line in p.read_text(encoding="utf-8").splitlines() if p.is_file() else []:
            if line.strip():
                r = json.loads(line)
                out[r["id"]] = r
    return out


def reader_words(rec):
    exp = rec.get("expected") or {}
    said = [x for e in (exp, exp.get("observed") or {}) for x in (e["reader"] if isinstance(e.get("reader"), list) else [e.get("reader")])]
    return {x.get("action") if isinstance(x, dict) else x for x in said} - {None}


def edited_cases(catalog, records):
    """The cases an edit makes: a design's host step names them, or no design does and their first build route is a field edit."""
    named, host = set(), set()
    for p in sorted((catalog / "designs").glob("*.json")):
        d = json.loads(p.read_text(encoding="utf-8"))
        for s in (d.get("steps") or []) + (d.get("source") or []) if isinstance(d, dict) else []:
            named |= set(s.get("case") or [])
            host |= set(s.get("case") or []) if s.get("where") == "host" else set()

    def first(r):   # one route, or a list of them
        b = r.get("build")
        b = b[0] if isinstance(b, list) and b else b
        return b if isinstance(b, dict) else {}
    return host | {c for c, r in records.items() if c not in named and first(r).get("by") == "field-edit"}


# ---- the tallies -------------------------------------------------------------------------------------------------------------------

SUBJECT = re.compile(r'^ +"(/cases/[^/"]+/subject)": \{')


def read_tally(path):
    """(cases, the /cases/<folder>/subject paths, whether anything is under /cases) of a tally as write_tally lays it out, read line by
    line: one may be gigabytes."""
    cases, subjects, folders = None, set(), False
    with open(path, encoding="utf-8") as f:
        for line in f:
            if cases is None and line.startswith(' "cases": {'):
                part = [line[len(' "cases": '):]]
                while part[0].rstrip() == "{" and not (len(part) > 1 and part[-1].startswith(" }")):
                    part.append(next(f))
                cases = json.loads("".join(part).rstrip().rstrip(","))
            elif m := SUBJECT.match(line):
                subjects.add(json.loads(f'"{m.group(1)}"'))
            folders = folders or line.lstrip().startswith('"/cases/')
    if cases is None:
        raise tl.Fatal(f"{path.name}: no cases in it, or not as tally.py writes a tally")
    return cases, subjects, folders


def tally_findings(fs, rules, records, edited, every):
    folder, where, far, unlooked = tl.REPO / "images" / fs, defaultdict(list), {}, 0
    tallies = sorted(folder.glob("*.tally.json"))
    for p in tallies:
        slug = p.name[:-len(".tally.json")]
        cases, subjects, folders = read_tally(p)
        log = folder / f"{slug}.build.json"
        build = json.loads(log.read_text(encoding="utf-8")) if log.is_file() else {"catalog": fs, "fixture": slug}
        aimed = set(fl.aimed_cases(build))
        got = tl.elsewhere(fs, cases, build, subjects, folders, lambda: tl.stored_walk(fl.read_json(p))[0][1], rules)
        unlooked += got is None
        for c, at in (got[0] if got else {}).items():
            far.setdefault(c, []).append(f"{slug} at {at}")
        for c in tl.held(cases) - aimed:
            where[c].append(f"{slug} at {cases[c]['at']}")
    out = [("elsewhere", c, some(v)) for c, v in sorted(far.items())]
    loud = {}
    for c in where:
        words = reader_words(records.get(c, {})) - {"reads-as-valid"}
        loud[c] = ", ".join([*sorted(words), *(["made by an edit"] if c in edited else [])])
    out += [("not-aimed", c, f"({loud[c]}) held by {some(where[c])}") for c in sorted(where) if loud[c]]
    quiet = [("not-aimed", c, f"held by {some(where[c])}") for c in sorted(where) if not loud[c]]
    return len(tallies), unlooked, out + (quiet if every else []), 0 if every else len(quiet)


def unbuilt_forms(fs, rules):
    """The findings of `unbuilt`. The small tallies first: a form found in one needs no look at one of gigabytes."""
    prefixes, left, forms, held = tl.plugin(fs).VOLUME_PREFIXES, {}, {}, set()
    for c, (rule, _) in rules.items():
        try:
            alts = tl.parse(rule) if rule != "-" else []
        except ValueError:
            continue   # tally.py check-rules reports it
        if len(alts) > 1:
            forms[c] = dict(zip(rule.split(" | "), alts))
            left[c] = dict(forms[c])
    tallies = sorted((tl.REPO / "images" / fs).glob("*.tally.json"), key=lambda p: p.stat().st_size)
    for p in tallies if left else ():
        here = tl.held(read_tally(p)[0])
        held |= set(here) & set(forms)
        look = [c for c in left if c in here and left[c]]
        for _, facts in tl.stored_walk(fl.read_json(p)) if look else ():
            for c in look if facts else ():
                left[c] = {t: a for t, a in left[c].items() if tl.evaluate_all([a], facts, prefixes) is None}
    out = []
    for c in sorted(left) if tallies else ():
        out += [("unbuilt", c, f"in no image: {t}") for t in left[c]] if c in held else [("unbuilt", c, f"none of its {len(forms[c])} forms is in an image")]
    return out


def some(found):
    return found[0] + (f" (+{len(found) - 1})" if len(found) > 1 else "")


# ---- the volumes nobody edited -----------------------------------------------------------------------------------------------------

def made_plain(fs, folder):
    """(name, image) of each of the plug-in's plain_volumes, made in `folder` with the pinned tools; the sector size of each is fixturelib's while it
    is in hand."""
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "phase2"))
    import envlib as el
    el.use(fs)
    volumes = el.FMT.plain_volumes()
    if not volumes:
        raise tl.Fatal(f"--make-plain: the plug-in of {fs} names no plain_volumes")
    for n, (argv, size, *sector) in enumerate(volumes):
        fl.SECTOR = sector[0] if sector else 512
        img = Path(folder) / f"plain-{n}.dd"
        with open(img, "wb") as f:
            f.truncate(size)
        r = el.run_tool([str(img) if a == "$IMG" else a for a in argv])
        if r["exit"]:
            raise tl.Fatal(f"plain volume: {' '.join(argv)}: exit {r['exit']}: {' '.join(r['output'])[-200:]}")
        yield " ".join(a for a in argv if a != "$IMG"), img
        img.unlink()


def plain_findings(fs, rules, edited, files, make):
    """The findings of `plain` and `held-before`, how many plain volumes were looked at, and how many bases of builds."""
    mod, met, own, looked, bases = tl.plugin(fs), defaultdict(list), defaultdict(list), 0, 0
    edits = {c: r for c, r in rules.items() if c in edited}

    def look(name, facts, skip=()):
        nonlocal looked
        looked += 1
        for c, at in tl.match(facts, edits, mod.VOLUME_PREFIXES).items():
            if c not in skip:
                met[c].append(f"{name} at {at}")

    for p in sorted((tl.REPO / ".corpus-work" / fs / "base").glob("*.json")):
        d = json.loads(p.read_text(encoding="utf-8"))
        for base in d["bases"]:
            bases += 1
            for c, at in tl.held_before(base["facts"], rules, mod, base["cases"], base["folders"]).items():
                own[c].append(f"{d['fixture']} at {at}")
    with tempfile.TemporaryDirectory(prefix="rule-check-") as work:
        for p in [q for f in map(Path, files) for q in (sorted(f.iterdir()) if f.is_dir() else [f])]:
            if p.suffix != ".json":
                tl.use_drives_of(fs, p)
                look(p.name, tl.file_facts(mod, tl.raw_disk(p, None, work), []))
                continue
            d = fl.read_json(p)
            if "images" in d:
                facts = next((f for _, f in tl.stored_walk(d) if f), None)
                if facts is None:
                    raise tl.Fatal(f"--plain {p.name}: a tally without facts")
                look(p.name, facts, tl.build_cases(fs, d["fixture"]))
            elif {"volume", "objects"} <= set(d):
                look(p.name, d)
            else:
                raise tl.Fatal(f"--plain {p.name}: neither a tally nor a facts file")
        for name, img in made_plain(fs, work) if make else ():
            look(name, tl.file_facts(mod, img, []))
    return looked, bases, [(check, c, f"{some(v)}: {rules[c][0]}") for check, m in (("held-before", own), ("plain", met)) for c, v in sorted(m.items())]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("fs")
    ap.add_argument("--plain", nargs="+", default=[], metavar="FILE", help="facts files, tallies or images of volumes nobody edited")
    ap.add_argument("--make-plain", action="store_true", help="make and tally the plug-in's plain_volumes")
    ap.add_argument("--all", action="store_true", help="list every case an image holds without aiming at it")
    ap.add_argument("--no-forms", action="store_true", help="leave out `unbuilt`, which reads the facts of most tallies")
    a = ap.parse_args()
    catalog = tl.REPO / "catalog" / a.fs
    if not (catalog / "case-rules.tsv").is_file():
        print(f"error: no {catalog / 'case-rules.tsv'}", file=sys.stderr)
        return 2
    try:
        rules, records, ok = tl.load_rules(a.fs), load_records(catalog), tl.rules_ok(a.fs, (*CHECKS, "checksum"))
        edited = edited_cases(catalog, records)
        volumes, bases, found = plain_findings(a.fs, rules, edited, a.plain, a.make_plain)
        tallies, unlooked, more, quiet = tally_findings(a.fs, rules, records, edited, a.all)
        found += more + ([] if a.no_forms else unbuilt_forms(a.fs, rules)) + sorted(rule_findings(rules), key=lambda x: CHECKS.index(x[0]))
        found += [("no-rule", c, r.get("scenario") or r.get("what") or "") for c, r in sorted(records.items())
                  if c not in rules and r.get("status") not in DEAD]
    except (tl.Fatal, fl.Fatal) as e:
        print(f"rule-check: {e}")
        return 2
    except (OSError, ValueError, KeyError, subprocess.CalledProcessError) as e:
        print(f"error: {type(e).__name__}: {e}", file=sys.stderr)
        return 2
    hits = {x[:2] for x in found}
    left = [x for x in found if x[:2] not in ok]
    idle = {"plain": not volumes, "held-before": not bases, "elsewhere": tallies == unlooked, "not-aimed": not tallies or not a.all, "unbuilt": not tallies or a.no_forms}
    left += [("stale", c, f"rule-ok.tsv accepts `{check}`, which is not found any more") for check, c in sorted(ok)
             if check != "checksum" and not idle.get(check) and (check, c) not in hits]
    for x in left:
        print("\t".join(x))
    count = lambda c: sum(x[0] == c for x in left)  # noqa: E731
    print(f"rule-check {a.fs}: {len(rules)} rules, {tallies} tallies, {volumes} plain volumes, {bases} bases of builds, {len(edited)} cases made by an edit; "
          + (", ".join(f"{count(c)} {c}" for c in (*CHECKS, "stale") if count(c)) or "nothing found") + f"; {len(hits & set(ok))} accepted"
          + (f"; elsewhere not checked in {unlooked} tallies (nothing under /cases, and tally_{a.fs}.py has no own_paths)" if unlooked else "")
          + ("; unbuilt not checked (--no-forms)" if a.no_forms else "")
          + (f"; {quiet} more cases held by an image that does not aim at them (--all)" if quiet else ""))
    return 1 if any(map(count, ERRORS)) else 0


if __name__ == "__main__":
    sys.exit(main())
