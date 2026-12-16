#!/usr/bin/env python3
"""The image tally: which catalog cases an image holds, from the format's own dump tools, for every case at once.

The format part (tally_<catalog>.py) walks the image and returns facts: a volume dict and one dict per inode in use, each mapping a
fact name to True (a tag), a number, a text, a list or an object. Every name is `<catalog>:<structure>.<field>`; the vocabulary is
the format part's VOCABULARY, and catalog/<catalog>/facts.md is generated from it (facts-md). The case rules
(catalog/<catalog>/case-rules.tsv: id, rule, note) are expressions over those facts; a case is held when its rule holds. The rules
only look at facts, so a tally's cases can be recomputed from the facts it stores (rematch), without the image.

Rule syntax: alternatives joined by ` | `, each a conjunction of atoms joined by ` & `. An atom is `name` (the fact is there and
not null or false), `!name` (it is not), or `name<op>value` with op one of = != >= <= > < (numbers compare as numbers, text
case-blind); `!name<op>value` negates the comparison. Atoms whose names start with the format's VOLUME_PREFIXES hold on the volume;
all the other atoms of one conjunction must hold on ONE object. Example: `ext4:sb.feature.inline_data & ext4:inode.type=dir &
ext4:inode.flag.inline_data`. A rule `-` means the case is not tallied (the note says why).

Usage:
    tally.py image IMG [--fs ext4] [--out FACTS.json]            the facts of one image, a raw disk or a store VHDX (runs the dump
                                                                  tools: in WSL for ext4)
    tally.py fixture SLUG [--fs ext4] [--image IMG] [--facts F]   tally a fixture's files from the store (the manifest's `images`
                                                                  with their roles; --image: just that file as the `image`; a VHDX
                                                                  is unpacked sparsely into a temporary folder, under
                                                                  $CORPUS_UNPACK_DIR when set, for the dump tools): writes
                                                                  images/<fs>/<slug>.tally.json, the record of what the fixture
                                                                  holds, and validates it against its schema; the facts also to
                                                                  --facts
    tally.py rematch SLUG... | --all [--fs ext4]                  rewrite each tally's `cases` from its stored facts with the
                                                                  current rules (no image, no dump tools); proofs and variants kept
    tally.py aimed SLUG [--fs ext4]                              exit 1 when a case the build log introduces has a rule the tally
                                                                  did not find held (count 0); the cases without a rule are counted
    tally.py match FACTS.json [--fs ext4]                        the cases a saved facts file holds, one per line
    tally.py check-rules [--fs ext4]                             rules that do not parse or name no known fact, and a facts.md that
                                                                  is not the one facts-md writes
    tally.py facts-md [--fs ext4]                                write catalog/<fs>/facts.md from the vocabulary
    tally.py compare A.tally.json B.tally.json                   exit 0 when both hold the same cases (count 1 or more), else the
                                                                  difference

Prints one line (match: one line per case). Exit 0 on success, 1 on a difference, bad rules or a tally that does not validate, 2
when it could not run. Python 3.9+, standard library only (schema validation with jsonschema when it is installed).
"""
import argparse
import importlib
import json
import os
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = next((p for p in HERE.parents if (p / "catalog").is_dir() and (p / "tools").is_dir()), HERE.parents[2])
sys.path.insert(0, str(HERE))
import fixturelib as fl  # noqa: E402
SCHEMA_ID = fl.schema_ref("tally")

ATOM = re.compile(r"^(!?)([A-Za-z0-9_.:+\-/]+?)(?:(>=|<=|!=|=|>|<)(.+))?$")


class Fatal(Exception):
    pass


def plugin(fs):
    try:
        return importlib.import_module(f"tally_{fs}")
    except ImportError as e:
        raise Fatal(f"no tally for {fs}: {e}")


# ---- rules ------------------------------------------------------------------------------------------------------------------------

def parse(rule):
    """'a & b>=2 | c' -> [[(neg, name, op, value), ...], ...]; raises ValueError on a bad atom."""
    alts = []
    for alt in rule.split(" | "):
        atoms = []
        for part in alt.split(" & "):
            part = part.strip()
            m = ATOM.match(part)
            if not part or not m:
                raise ValueError(f"bad atom {part!r}")
            atoms.append((m.group(1) == "!", m.group(2), m.group(3), m.group(4).strip() if m.group(4) is not None else None))
        alts.append(atoms)
    return alts


def rules_path(fs):
    return REPO / "catalog" / fs / "case-rules.tsv"


def load_rules(fs, path=None):
    """{id: (rule, note)} from catalog/<fs>/case-rules.tsv."""
    p = Path(path) if path else rules_path(fs)
    out = {}
    if not p.is_file():
        return out
    for n, line in enumerate(p.read_text(encoding="utf-8").splitlines()):
        if n == 0 or not line.strip() or line.startswith("#"):
            continue
        parts = line.split("\t")
        out[parts[0]] = (parts[1].strip() if len(parts) > 1 else "-", parts[2].strip() if len(parts) > 2 else "")
    return out


def is_volume(name, prefixes):
    return name.startswith(prefixes)


def atom_holds(atom, d):
    neg, name, op, val = atom
    v = d.get(name)
    if op is None:
        r = v is not None and v is not False
    elif v is None:
        r = False
    else:
        try:
            a, b = (int(v), int(val, 0)) if not isinstance(v, (bool, list, dict)) else (None, None)
        except (TypeError, ValueError):
            a = b = None
        if a is not None:
            r = {"=": a == b, "!=": a != b, ">=": a >= b, "<=": a <= b, ">": a > b, "<": a < b}[op]
        else:
            s, t = str(v).lower(), val.lower()
            r = {"=": s == t, "!=": s != t}.get(op, False)
    return not r if neg else r


def evaluate_all(alts, facts, prefixes):
    """Where the rule holds: 'volume', the paths of every object that satisfies it (in walk order), or None."""
    paths = []
    for atoms in alts:
        vol = [a for a in atoms if is_volume(a[1], prefixes)]
        obj = [a for a in atoms if not is_volume(a[1], prefixes)]
        if not all(atom_holds(a, facts["volume"]) for a in vol):
            continue
        if not obj:
            return "volume"
        paths += [o.get("path", "?") for o in facts["objects"] if all(atom_holds(a, o) for a in obj)]
    return list(dict.fromkeys(paths)) or None


def found_all(facts, rules, prefixes):
    """{id: 'volume' | [paths]} of every case whose rule holds on the facts."""
    found = {}
    for cid, (rule, _) in sorted(rules.items()):
        if rule == "-":
            continue
        try:
            where = evaluate_all(parse(rule), facts, prefixes)
        except ValueError:
            continue
        if where is not None:
            found[cid] = where
    return found


def match(facts, rules, prefixes):
    """{id: 'volume' or the first object's path} of every case whose rule holds on the facts."""
    return {cid: w if w == "volume" else w[0] for cid, w in found_all(facts, rules, prefixes).items()}


def preferred(cid, paths):
    """The object a case entry points at: the one the build made for the case (/cases/<ID>/subject, then anything under
    /cases/<ID>/) when it satisfies the rule, else the first whose path has no control character (an encrypted name's raw
    bytes can hold a newline, which the tally schema's `at` does not allow), else the first."""
    subject, under = f"/cases/{cid}/subject", f"/cases/{cid}/"
    if subject in paths:
        return subject
    plain = next((p for p in paths if not any(ord(ch) < 32 for ch in p)), paths[0])
    return next((p for p in paths if p.startswith(under)), plain)


def printable_at(path, facts):
    """`path`, or `<N>` (its object number) when the path holds a control character: an encrypted name's raw bytes, which the
    tally schema's `at` does not allow."""
    if not any(ord(ch) < 32 for ch in path):
        return path
    n = next((number_of(o) for o in facts.get("objects") or [] if o.get("path") == path), None)
    return f"<{n}>" if n is not None else path


def number_of(o):
    """An object's number in its facts (`<catalog>:inode.number`), or None."""
    return next((v for k, v in o.items() if k.endswith(":inode.number") and isinstance(v, int)), None)


def view_renames(fs, slug, objects):
    """{dump path: view path} for the objects (the facts of the `image` file, each with its `path`) whose dump path is not a line
    of the fixture's loaded view but whose object number is (the view's `object`). Empty when the fixture has no view yet."""
    if not objects:
        return {}
    man = REPO / "images" / fs / f"{slug}.manifest.json"
    views = (json.loads(man.read_text(encoding="utf-8")).get("views") or []) if man.is_file() else []
    view = next((v.get("file") for v in views if isinstance(v, dict) and v.get("reading") == "loaded"), None) \
        or next((v.get("file") for v in views if isinstance(v, dict)), None) \
        or f"{slug}.view.jsonl"   # observed for the first time: the view is written, the manifest not yet
    vp = REPO / "images" / fs / view
    if not vp.is_file():
        return {}
    by_object, paths = {}, set()
    for line in vp.read_text(encoding="utf-8").splitlines():
        o = json.loads(line) if line.strip() else {}
        if isinstance(o.get("path"), str):
            paths.add(o["path"])
            if isinstance(o.get("object"), int):
                by_object.setdefault(o["object"], o["path"])
    out = {}
    for o in objects:
        p, ino = o.get("path"), number_of(o)
        if isinstance(p, str) and p not in paths and ino in by_object:
            out[p] = by_object[ino]
    return out


def held(cases):
    """The case IDs a tally's `cases` says the fixture holds: a rule that holds (count 1 or more)."""
    return {cid for cid, e in cases.items() if isinstance(e, dict) and isinstance(e.get("count"), int) and e["count"] >= 1}


def vocabulary_names(mod):
    return [v[0] for v in mod.VOCABULARY]


def check_rules(rules, mod, fs):
    bad = []
    names = vocabulary_names(mod)
    for cid, (rule, note) in sorted(rules.items()):
        if rule == "-":
            if not note:
                bad.append(f"{cid}: rule '-' without a reason")
            continue
        try:
            alts = parse(rule)
        except ValueError as e:
            bad.append(f"{cid}: {e}")
            continue
        for atoms in alts:
            for _, name, _, _ in atoms:
                if not name.startswith(fs + ":"):
                    bad.append(f"{cid}: fact {name!r} does not start with {fs + ':'!r}")
                elif name.endswith(".") or not any(name == f or (f.endswith(".") and name.startswith(f)) for f in names):
                    bad.append(f"{cid}: unknown fact {name!r}")
    return bad


def facts_md_path(fs):
    return REPO / "catalog" / fs / "facts.md"


# ---- tallies ----------------------------------------------------------------------------------------------------------------------

def fixture_images(fs, slug, images=None):
    """[(path, role)] of a fixture's files: the given list, else the manifest's `images`, else <slug>-img0.vhdx as the `image`.
    The file whose role is `image` (the one a reader opens) comes first."""
    store = fl.image_dir(fs)
    if images is None:
        man = REPO / "images" / fs / f"{slug}.manifest.json"
        if man.is_file():
            entries = json.loads(man.read_text(encoding="utf-8")).get("images") or []
            # a new fixture's manifest still holds the template's placeholders until regen-fixture.py writes it
            images = [(store / e["file"], e.get("role", "image")) for e in entries if "<fill:" not in json.dumps(e)]
        if not images:   # no manifest yet: <slug>-img0.vhdx, and the files <slug>-img1.vhdx, ... beside it with the format's
            ext = "." + fl.CONTAINER   # SIBLING_ROLES (ext4: the external journal device)
            images = [(store / f"{slug}-img0{ext}", "image")]
            for n, role in enumerate(getattr(plugin(fs), "SIBLING_ROLES", ()), 1):
                if not (store / f"{slug}-img{n}{ext}").is_file():
                    break
                images.append((store / f"{slug}-img{n}{ext}", role))
    images = [(Path(p), r) for p, r in images]
    if sum(r == "image" for _, r in images) != 1:
        raise Fatal(f"{slug}: a fixture has exactly one file with role 'image', got roles {[r for _, r in images]}")
    return sorted(images, key=lambda x: x[1] != "image")


def build_cases(fs, slug):
    """The case IDs the fixture's build log introduces ([] without a record)."""
    p = REPO / "images" / fs / f"{slug}.build.json"
    return fl.aimed_cases(json.loads(p.read_text(encoding="utf-8"))) if p.is_file() else []


def compute_cases(fs, slug, walked, rules, aimed, proofs=None, variants=None, old_cases=None):
    """The `cases` of a tally from the facts of its walked files: walked = [(file name, facts or None)] with the `image` file first,
    facts {"volume", "objects": [{..., "path"}]}.

    A case entry is {"file"?, "at", "count"}: the first walked file whose facts satisfy the case's rule (`file` only when it is not
    the `image` file), `volume` or the preferred object (preferred()), and how many objects satisfy it; a case with a proof is where
    the proof looked (/cases/<ID>/subject, else the volume). Each case the build aimed at is listed too: where the rule holds nowhere,
    at its own object (`/cases/<ID>/subject`, `/cases/<ID>`) or the volume, with count 0, or no count when the case has no rule.
    `proofs` and `variants` ({id: {...}}) set the entries' `proof` and `variant`; the old cases' are kept otherwise."""
    mod = plugin(fs)
    cases = {}
    image_file = walked[0][0]
    for name, facts in walked:
        if facts is None:
            continue
        for cid, where in found_all(facts, rules, mod.VOLUME_PREFIXES).items():
            if cid not in cases:
                cases[cid] = {"file": name, "at": "volume", "count": 1} if where == "volume" else \
                    {"file": name, "at": printable_at(preferred(cid, where), facts), "count": len(where)}
    image_facts = walked[0][1] or {"objects": []}
    image_paths = {o.get("path") for o in image_facts["objects"]}
    for cid in aimed:
        if cid not in cases:
            at = next((x for x in (f"/cases/{cid}/subject", f"/cases/{cid}") if x in image_paths), "volume")
            cases[cid] = {"file": image_file, "at": at}
            if rules.get(cid, ("-", ""))[0] != "-":
                cases[cid]["count"] = 0
    old_cases = old_cases or {}
    for cid, c in cases.items():
        for field, given in (("proof", proofs), ("variant", variants)):
            if given is not None and cid in given:
                if given[cid]:
                    c[field] = given[cid]
            elif isinstance(old_cases.get(cid), dict) and old_cases[cid].get(field):
                c[field] = old_cases[cid][field]
    for cid, c in cases.items():   # a case with a proof is where the proof looked: its subject, or the volume that carries it
        if c.get("proof") and c["file"] == image_file:
            kept = old_cases.get(cid, {}).get("at") if not (proofs and cid in proofs) else None
            c["at"] = kept or (f"/cases/{cid}/subject" if f"/cases/{cid}/subject" in image_paths else "volume")
    # A path is the one a reader sees: where the dump tools name an object differently from the driver (an encrypted name, which
    # debugfs prints as ciphertext), the loaded view's path for the same object number replaces it.
    renames = view_renames(fs, slug, image_facts["objects"])
    for c in cases.values():
        if c["file"] == image_file:
            c["at"] = renames.get(c["at"], c["at"])
            del c["file"]
    return {c: cases[c] for c in sorted(cases)}


def stored_walk(tally):
    """[(file name, facts or None)] of a tally file's images: the stored facts with each object's path, the `image` file first."""
    out = []
    for e in tally.get("images") or []:
        if not isinstance(e, dict):
            continue
        facts = None
        if e.get("tallied"):
            facts = {"volume": e.get("volume") or {},
                     "objects": [dict(f, path=p) for p, f in (e.get("objects") or {}).items()]}
        out.append((e.get("file"), facts, e.get("role")))
    out.sort(key=lambda x: x[2] != "image")
    return [(n, f) for n, f, _ in out]


def recomputed_cases(fs, slug, tally, rules=None):
    """The cases the current rules give for a tally's stored facts (what rematch would write)."""
    rules = load_rules(fs) if rules is None else rules
    return compute_cases(fs, slug, stored_walk(tally), rules, build_cases(fs, slug), old_cases=tally.get("cases") or {})


def write_tally(fs, slug, entries, cases):
    dest = REPO / "images" / fs / f"{slug}.tally.json"
    out = {"$schema": SCHEMA_ID, "fixture": slug, "catalog": fs, "images": entries, "cases": cases}
    fl.write_json(dest, out, indent=1, sort_keys=True, ensure_ascii=False)   # as it is encoded: a tally may be gigabytes
    return out, dest


def raw_disk(path, raw, work):
    """The raw disk a dump tool reads for the fixture file `path`: raw[name] when the caller has unpacked it already, the file
    itself when it is not a container, else the disk unpacked from the store file into `work` (fixturelib.unpack_image)."""
    if raw and path.name in raw:
        return Path(raw[path.name])
    if path.suffix != "." + fl.CONTAINER:
        return path
    return fl.unpack_image(path, Path(work) / fl.work_name(path.name))


def tally_fixture(fs, slug, image=None, facts_out=None, rules_file=None, images=None, aimed=None, proofs=None, variants=None,
                  raw=None):
    """Tally every file of a fixture whose role the format's tally reads (TALLY_ROLES, default only `image`) and write
    images/<fs>/<slug>.tally.json: the facts of each walked file (objects keyed by path) and the case entries (compute_cases;
    `aimed` default: the build log's). A store file (a VHDX) is read through its disk: `raw` {file name: raw disk path} when the
    caller unpacked it, else unpacked into a temporary folder. Returns (tally, its path, {file name: facts as the format part
    returned them})."""
    import tempfile
    mod = plugin(fs)
    if image is not None and images is None:
        images = [(Path(image), "image")]
    files = fixture_images(fs, slug, images)
    for p, _ in files:
        if not p.is_file():
            raise Fatal(f"image not found: {p}")
    dest = REPO / "images" / fs / f"{slug}.tally.json"
    old = fl.read_json(dest) if dest.is_file() else {}
    roles = getattr(mod, "TALLY_ROLES", ("image",))
    entries, walked, all_facts = [], [], {}
    with tempfile.TemporaryDirectory(prefix="tally-", dir=os.environ.get("CORPUS_UNPACK_DIR")) as work:
        for p, role in files:
            e = {"file": p.name, "role": role, "tallied": role in roles}
            facts = None
            if e["tallied"]:
                facts = mod.facts(raw_disk(p, raw, work))
                # objects in path order, the order the tally file stores them in, so a rematch from the file finds the same first
                # object
                facts["objects"] = sorted(facts["objects"], key=lambda o: o.get("path", "?"))
                all_facts[p.name] = facts
                e.update(volume=facts["volume"],
                         objects={o.get("path", "?"): {k: v for k, v in o.items() if k != "path"} for o in facts["objects"]},
                         errors=facts["errors"])
            entries.append(e)
            walked.append((p.name, facts))
    cases = compute_cases(fs, slug, walked, load_rules(fs, rules_file), aimed if aimed is not None else build_cases(fs, slug),
                          proofs, variants, old.get("cases") if isinstance(old.get("cases"), dict) else {})
    out, dest = write_tally(fs, slug, entries, cases)
    if facts_out:
        Path(facts_out).write_text(json.dumps(all_facts if len(all_facts) > 1 else next(iter(all_facts.values())),
                                              ensure_ascii=False) + "\n", encoding="utf-8")
    return out, dest, all_facts


def rematch(fs, slug, rules=None):
    """Rewrite a tally's `cases` from its stored facts with the current rules; returns (changed, path)."""
    dest = REPO / "images" / fs / f"{slug}.tally.json"
    tally = fl.read_json(dest)
    cases = recomputed_cases(fs, slug, tally, rules)
    changed = cases != tally.get("cases")
    if changed:
        write_tally(fs, slug, tally.get("images") or [], cases)
    return changed, dest


def missing_aimed(tally):
    """The cases the build aimed at that the tally does not show held: (with a rule and not found, without a rule)."""
    keyed = sorted(c for c, e in tally.get("cases", {}).items() if e.get("count") == 0)
    unkeyed = sorted(c for c, e in tally.get("cases", {}).items() if "count" not in e)
    return keyed, unkeyed


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["image", "fixture", "rematch", "aimed", "match", "check-rules", "facts-md", "compare"])
    ap.add_argument("args", nargs="*")
    ap.add_argument("--fs", default="ext4", help="the catalog")
    ap.add_argument("--out")
    ap.add_argument("--image")
    ap.add_argument("--facts")
    ap.add_argument("--all", action="store_true", help="rematch: every tally of images/<fs>/")
    ap.add_argument("--rules", help="default: catalog/<fs>/case-rules.tsv")
    a = ap.parse_args()
    try:
        if a.cmd == "image":
            import tempfile
            with tempfile.TemporaryDirectory(prefix="tally-", dir=os.environ.get("CORPUS_UNPACK_DIR")) as work:
                facts = plugin(a.fs).facts(raw_disk(Path(a.args[0]), None, work))
            text = json.dumps(facts, ensure_ascii=False, indent=1)
            if a.out:
                Path(a.out).write_text(text + "\n", encoding="utf-8")
                print(f"tally image: {len(facts['objects'])} objects, {len(facts['volume'])} volume facts -> {a.out}")
            else:
                print(text)
            return 0
        if a.cmd == "fixture":
            out, dest, _ = tally_fixture(a.fs, a.args[0], a.image, a.facts, a.rules)
            fl.refresh_manifest_hashes(dest.with_name(f"{a.args[0]}.manifest.json"))
            fl.validate_written([dest], "tally")
            walked = [e for e in out["images"] if e["tallied"]]
            errs = sum(len(e["errors"]) for e in walked)
            ruled = len([r for r, _ in load_rules(a.fs, a.rules).values() if r != "-"])
            print(f"tally {a.args[0]}: {len(held(out['cases']))} cases of {ruled} with a rule, {len(walked)} of "
                  f"{len(out['images'])} file(s), {sum(len(e['objects']) for e in walked)} objects"
                  + (f", {errs} error(s)" if errs else "") + f" -> {dest.relative_to(REPO).as_posix()}")
            return 0
        if a.cmd == "rematch":
            folder = REPO / "images" / a.fs
            slugs = sorted(p.name[:-len(".tally.json")] for p in folder.glob("*.tally.json")) if a.all else a.args
            if not slugs:
                raise Fatal("give SLUG... or --all")
            rules = load_rules(a.fs, a.rules)
            changed = [s for s in slugs if rematch(a.fs, s, rules)[0]]
            for s in changed:
                fl.refresh_manifest_hashes(folder / f"{s}.manifest.json")
            fl.validate_written([folder / f"{s}.tally.json" for s in changed], "rematch")
            print(f"rematch: {len(slugs)} tally(ies), {len(changed)} rewritten" + (f" ({', '.join(changed)})" if changed else ""))
            return 0
        if a.cmd == "aimed":
            p = REPO / "images" / a.fs / f"{a.args[0]}.tally.json"
            if not p.is_file():
                raise Fatal(f"{p.name} is missing: run tally.py fixture {a.args[0]} first")
            keyed, unkeyed = missing_aimed(json.loads(p.read_text(encoding="utf-8")))
            print(f"aimed {a.args[0]}: {len(keyed)} introduced case(s) not held in the tally"
                  + (f" ({', '.join(keyed)})" if keyed else "") + f", {len(unkeyed)} without a rule")
            return 1 if keyed else 0
        if a.cmd == "match":
            facts = json.loads(Path(a.args[0]).read_text(encoding="utf-8"))
            for cid, where in match(facts, load_rules(a.fs, a.rules), plugin(a.fs).VOLUME_PREFIXES).items():
                print(f"{cid}\t{where}")
            return 0
        if a.cmd == "check-rules":
            rules = load_rules(a.fs, a.rules)
            mod = plugin(a.fs)
            bad = check_rules(rules, mod, a.fs)
            md = facts_md_path(a.fs)
            if not md.is_file() or md.read_text(encoding="utf-8") != mod.facts_md():
                bad.append(f"{md.relative_to(REPO).as_posix()} is not what `tally.py facts-md` writes from the vocabulary")
            for b in bad:
                print(b)
            print(f"check-rules: {len(rules)} rules, {len(bad)} problem(s)")
            return 1 if bad else 0
        if a.cmd == "facts-md":
            md = facts_md_path(a.fs)
            md.write_text(plugin(a.fs).facts_md(), encoding="utf-8", newline="\n")
            print(f"facts-md: {md.relative_to(REPO).as_posix()} written")
            return 0
        if a.cmd == "compare":
            x, y = (held(json.loads(Path(p).read_text(encoding="utf-8"))["cases"]) for p in a.args[:2])
            only_a, only_b = sorted(set(x) - set(y)), sorted(set(y) - set(x))
            if only_a or only_b:
                print(f"tally compare: differ; only in the first: {', '.join(only_a) or '-'}; only in the second: {', '.join(only_b) or '-'}")
                return 1
            print(f"tally compare: same {len(x)} cases")
            return 0
    except Fatal as e:
        print(f"tally: {e}")
        return 2
    except fl.Fatal as e:  # a file written does not validate
        print(f"tally: {e}")
        return 1
    except (OSError, IndexError, ValueError, KeyError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    return 2


if __name__ == "__main__":
    sys.exit(main())
