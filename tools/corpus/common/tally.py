#!/usr/bin/env python3
"""The image tally: which catalog cases an image holds, from the format's own dump tools, for every case at once.

The format part (tally_<catalog>.py) walks the image and returns facts: a volume dict and one dict per inode in use, each mapping a
fact name to True (a tag), a number, a text, a list or an object. Every name is `<catalog>:<structure>.<field>`; the vocabulary is
the format part's VOCABULARY, and catalog/<catalog>/facts.md is generated from it (facts-md). The tally rules
(catalog/<catalog>/tally-rules.tsv: id, rule, note) are expressions over those facts; a case is held when its rule holds. The rules
only look at facts, so a tally's cases can be recomputed from the facts it stores (rematch), without the image.

Rule syntax: alternatives joined by ` | `, each a conjunction of atoms joined by ` & `. An atom is `name` (the fact is there and
not null or false), `!name` (it is not), or `name<op>value` with op one of = != >= <= > < (numbers compare as numbers, text
case-blind) or ~ (the fact is a list with that entry); `!name<op>value` negates the comparison. Atoms whose names start with the format's VOLUME_PREFIXES hold on the volume;
all the other atoms of one conjunction must hold on ONE object. Example: `ext4:sb.feature.inline_data & ext4:inode.type=dir &
ext4:inode.flag.inline_data`. A rule `-` means the case is not tallied (the note says why).

Usage:
    tally.py image IMG [--fs FS] [--out FACTS.json]            the facts of one image, a raw disk or a store VHDX (runs the dump
                                                                  tools: in WSL); --sector-size N: of a disk that is no fixture's,
                                                                  else what the build log of the fixture <slug>-img<N> says
    tally.py fixture SLUG [--fs FS] [--image IMG] [--facts F]   tally a fixture's files from the store (the manifest's `images`
                                                                  with their roles; --image: just that file as the `image`; a VHDX
                                                                  is unpacked sparsely into a temporary folder, under
                                                                  $CORPUS_UNPACK_DIR when set, for the dump tools): writes
                                                                  images/<fs>/<slug>.tally.json, the record of what the fixture
                                                                  holds, and validates it against its schema; the facts also to
                                                                  --facts
    tally.py rematch SLUG... | --all [--fs FS]                  rewrite each tally's `cases` from its stored facts with the
                                                                  current rules (no image, no dump tools); proofs and variants kept
    tally.py aimed SLUG [--fs FS]                              exit 1 when a case the build log introduces has a rule the tally
                                                                  did not find held (count 0); the cases without a rule are counted
    tally.py elsewhere SLUG [--fs FS]                          exit 1 when a case the build log introduces has an object of its own
                                                                  on which its rule does not hold, while it holds on another object;
                                                                  `not checked` when nothing says which objects are a case's own;
                                                                  catalog/<fs>/rule-ok.tsv accepts one (`elsewhere <id> <reason>`)
    tally.py checksums SLUG [--fs FS]                          exit 1 when an object of an image has a wrong checksum (the tally part's
                                                                  WRONG_CHECKSUMS) and nobody said so: no introduced case about a wrong
                                                                  checksum on that object, no `accepted` in the design; `not checked`
                                                                  when the tally part names none
    tally.py match FACTS.json [--fs FS]                        the cases a saved facts file holds, one per line
    tally.py check-rules [--fs FS]                             rules that do not parse or name no known fact, and a facts.md that
                                                                  is not the one facts-md writes
    tally.py facts-md [--fs FS]                                write catalog/<fs>/facts.md from the vocabulary
    tally.py compare A.tally.json B.tally.json                   exit 0 when both hold the same cases (count 1 or more), else the
                                                                  difference

--fs is the catalog; without it, the first part of the slug (or of the file's name). Commands with neither need it.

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
import casebook  # noqa: E402
import fixturelib as fl  # noqa: E402
SCHEMA_ID = fl.schema_ref("tally")

ATOM = re.compile(r"^(!?)([A-Za-z0-9_.:+\-/]+?)(?:(>=|<=|!=|=|>|<|~)(.+))?$")


class Fatal(Exception):
    pass


def plugin(fs):
    try:
        return importlib.import_module(f"tally_{fs}")
    except ImportError as e:
        raise Fatal(f"no tally for {fs}: {e}")


def view_path_of(fs):
    """The format's view_path(path): the path in the view of an object whose path in the tally is another (an LV's of its second
    segment), or None when the format has none: every object has its path in the view, or is in no view."""
    try:
        return getattr(plugin(fs), "view_path", None)
    except Fatal:
        return None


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
    return REPO / "catalog" / fs / "tally-rules.tsv"


def load_rules(fs, path=None):
    """{id: (rule, note)} from catalog/<fs>/tally-rules.tsv."""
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
    elif op == "~":
        r = isinstance(v, list) and val.lower() in (str(x).lower() for x in v)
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


def names_of(fs):
    """The catalog's names.tsv, for the scripts that ask for the folders of many cases."""
    return casebook.names(REPO / "catalog" / fs)


def preferred(paths, folders):
    """The object a case entry points at: the one the build made for the case (/cases/<name>/subject for a name in `folders`, then anything under
    /cases/<name>/) when it satisfies the rule, else the first whose path has no control character (an encrypted name's raw
    bytes can hold a newline, which the tally schema's `at` does not allow), else the first."""
    subject = next((x for n in folders if (x := f"/cases/{n}/subject") in paths), None)
    if subject:
        return subject
    plain = next((p for p in paths if not any(ord(ch) < 32 for ch in p)), paths[0])
    return next((p for p in paths if p.startswith(tuple(f"/cases/{n}/" for n in folders))), plain)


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


def view_after_replay(fs, slug):
    """Whether the fixture's view, as its manifest says, shows the volume after a replay of its log (fixturelib.replayed)."""
    mp = REPO / "images" / fs / f"{slug}.manifest.json"
    views = json.loads(mp.read_text(encoding="utf-8")).get("views") or [] if mp.is_file() else []
    return any(fl.replayed(fs, v.get("mount")) for v in views if isinstance(v, dict))


def view_renames(fs, slug, objects, view=None):
    """{dump path: view path} for the objects (the facts of the `image` file, each with its `path`) whose dump path is not a line
    of the view but whose object number is (the view's `object`). `view`: the view of the volume as it lies, which observe gives;
    else the fixture's own. Empty when there is no view yet."""
    if not objects:
        return {}
    vp = Path(view) if view else REPO / "images" / fs / f"{slug}.view.jsonl"
    if not vp.is_file():
        return {}
    by_object, paths = {}, set()
    for line in vp.read_text(encoding="utf-8").split("\n"):   # not splitlines: a name may hold U+2028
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
    own = {f"WRONG_CHECKSUMS {rule!r}": (rule, "") for rule in getattr(mod, "WRONG_CHECKSUMS", ())}   # a misspelt fact would find nothing
    for cid, (rule, note) in [*sorted(rules.items()), *own.items()]:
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


def sibling_role(fs, build, n):
    """The role of a fixture's disk <slug>-img<n>, n from 1: what its build log says (fixturelib.device_roles), else the tally
    part's SIBLING_ROLES in order (ext4: the external journal device, a second volume a step made); None: not known."""
    roles = getattr(plugin(fs), "SIBLING_ROLES", ())
    return fl.device_roles(build).get(n) or (roles[n - 1] if n <= len(roles) else None)


def use_drives_of(fs, path, size=None):
    """Set fixturelib.SECTOR for one image file: `size` when given, else what the build log of its fixture (<slug>-img<N>) says, else what
    the file says when it is a stored VHDX, else 512."""
    m = re.fullmatch(r"(.+)-img\d+", Path(path).name.split(".")[0])
    made = REPO / "images" / fs / f"{m[1]}.build.json" if m else None
    fl.use_drives(fl.read_json(made) if made and made.is_file() else {}, path)
    if size:
        if size not in fl.SECTOR_SIZES:
            raise Fatal(f"a sector size is one of {fl.SECTOR_SIZES}: {size}")
        fl.SECTOR = size


def file_facts(mod, disk, others):
    """The format part's facts of one raw disk. A tally part with SIBLING_FACTS = True reads the fixture's other disks with it (an
    LVM volume group over several disks, an XFS external log): facts(disk, others), others = [(raw disk, role)]. A tally keys its objects
    by path, so two objects with one path, or one without, are an error: the second would replace the first."""
    facts = mod.facts(disk, others) if getattr(mod, "SIBLING_FACTS", False) else mod.facts(disk)
    seen, twice = set(), []
    for o in facts["objects"]:
        p = o.get("path")
        if p in seen or not p:
            twice.append(p)
        seen.add(p)
    if twice:
        raise Fatal(f"{len(twice)} object(s) of {Path(disk).name} without a path of their own: {', '.join(ascii(p) for p in twice[:3])}: the format's "
                    "tally part gives each object its own (`<N>`, its number, where the names are the same)")
    return facts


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
        if not images:   # no manifest yet: <slug>-img0.vhdx, and the files <slug>-img1.vhdx, ... beside it with their
            ext = "." + fl.CONTAINER   # roles (sibling_role)
            images = [(store / f"{slug}-img0{ext}", "image")]
            record = REPO / "images" / fs / f"{slug}.build.json"
            build = json.loads(record.read_text(encoding="utf-8")) if record.is_file() else {}
            for n in range(1, 100):
                role = sibling_role(fs, build, n)
                if role is None or not fl.is_kept(store / f"{slug}-img{n}{ext}"):
                    break
                images.append((store / f"{slug}-img{n}{ext}", role))
    images = [(Path(p), r) for p, r in images]
    if sum(r == "image" for _, r in images) != 1:
        raise Fatal(f"{slug}: a fixture has exactly one file with role 'image', got roles {[r for _, r in images]}")
    return sorted(images, key=lambda x: x[1] != "image")


def build_cases(fs, slug):
    """The cases the fixture's build log introduces, under today's names ([] without a record)."""
    p = REPO / "images" / fs / f"{slug}.build.json"
    return fl.aimed_cases(json.loads(p.read_text(encoding="utf-8")), names_of(fs)) if p.is_file() else []


def compute_cases(fs, slug, walked, rules, aimed, proofs=None, variants=None, old_cases=None, view=None):
    """The `cases` of a tally from the facts of its walked files: walked = [(file name, facts or None)] with the `image` file first,
    facts {"volume", "objects": [{..., "path"}]}.

    A case entry is {"file"?, "at", "count"}: the first walked file whose facts satisfy the case's rule (`file` only when it is not
    the `image` file), `volume` or the preferred object (an own_paths one, else preferred()), and how many objects satisfy it; a case with a proof is where
    the proof looked (/cases/<name>/subject, else the volume). Each case the build aimed at is listed too: where the rule holds nowhere,
    at its own object (`/cases/<name>/subject`, `/cases/<name>`) or the volume, with count 0, or no count when the case has no rule.
    `proofs` and `variants` ({id: {...}}) set the entries' `proof` and `variant`; the old cases' are kept otherwise."""
    mod = plugin(fs)
    record = REPO / "images" / fs / f"{slug}.build.json"
    build = json.loads(record.read_text(encoding="utf-8")) if record.is_file() else {"catalog": fs}
    rows = names_of(fs)
    folders = lambda cid: fl.case_folder(build, cid, rows)  # noqa: E731
    cases = {}
    image_file = walked[0][0]
    for name, facts in walked:
        if facts is None:
            continue
        for cid, where in found_all(facts, rules, mod.VOLUME_PREFIXES).items():
            if cid not in cases:
                if where != "volume" and hasattr(mod, "own_paths"):   # the case's own objects first
                    own = own_paths(mod, folders(cid), facts["objects"], ())
                    where = sorted(where, key=lambda p: not is_own(p, own))
                cases[cid] = {"file": name, "at": "volume", "count": 1} if where == "volume" else \
                    {"file": name, "at": printable_at(preferred(where, folders(cid)), facts), "count": len(where)}
    image_facts = walked[0][1] or {"objects": []}
    image_paths = {o.get("path") for o in image_facts["objects"]}
    for cid in aimed:
        if cid not in cases:
            at = next((x for end in ("/subject", "") for n in folders(cid) if (x := f"/cases/{n}{end}") in image_paths), "volume")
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
            c["at"] = kept or next((x for n in folders(cid) if (x := f"/cases/{n}/subject") in image_paths), "volume")
    # A path is the one a reader sees: where the dump tools name an object differently from the driver (an encrypted name, which
    # debugfs prints as ciphertext), the view's path for the same object number replaces it. The names are those of the volume as it
    # lies, as the facts are: a view after a replay (the fixture's own, when observe gives none) may show another object under a
    # number, so then no name is taken from it and the stored one stays.
    after = view is None and view_after_replay(fs, slug)
    renames = {} if after else view_renames(fs, slug, image_facts["objects"], view)
    for cid, c in cases.items():
        if c["file"] == image_file:
            c["at"] = renames.get(c["at"], c["at"])
            old = old_cases.get(cid)
            was = old.get("at") if isinstance(old, dict) and "file" not in old else None
            if after and c["at"] != "volume" and isinstance(was, str) and was.startswith("/") and was not in image_paths:
                c["at"] = was   # a name that only a view has: observe's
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
                  raw=None, view=None):
    """Tally every file of a fixture whose role the format's tally reads (TALLY_ROLES, default only `image`) and write
    images/<fs>/<slug>.tally.json: the facts of each walked file (objects keyed by path) and the case entries (compute_cases;
    `aimed` default: the build log's). A store file (a VHDX) is read through its disk: `raw` {file name: raw disk path} when the
    caller unpacked it, else unpacked into a temporary folder. `view`: view_renames'. Returns (tally, its path, {file name: facts as the format part
    returned them})."""
    import tempfile
    mod = plugin(fs)
    if image is not None and images is None:
        images = [(Path(image), "image")]
    files = fixture_images(fs, slug, images)
    made = REPO / "images" / fs / f"{fl.image_owner(files[0][0].name) or slug}.build.json"
    fl.use_drives(fl.read_json(made) if made.is_file() else {}, files[0][0])   # the format's part reads fixturelib.SECTOR
    for p, _ in files:
        if not fl.is_kept(p):
            raise Fatal(f"image not found: {p}")
    dest = REPO / "images" / fs / f"{slug}.tally.json"
    old = fl.read_json(dest) if dest.is_file() else {}
    roles = getattr(mod, "TALLY_ROLES", ("image",))
    entries, walked, all_facts = [], [], {}
    with tempfile.TemporaryDirectory(prefix="tally-", dir=os.environ.get("CORPUS_UNPACK_DIR")) as work:
        disks = {}
        if getattr(mod, "SIBLING_FACTS", False):   # every disk at once
            disks = {p.name: raw_disk(p, raw, work) for p, _ in files}
        for p, role in files:
            e = {"file": p.name, "role": role, "tallied": role in roles}
            facts = None
            if e["tallied"]:
                facts = file_facts(mod, disks.get(p.name) or raw_disk(p, raw, work),
                                   [(disks[q.name], r) for q, r in files if q != p and q.name in disks])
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
                          proofs, variants, old.get("cases") if isinstance(old.get("cases"), dict) else {}, view)
    out, dest = write_tally(fs, slug, entries, cases)
    if facts_out:
        Path(facts_out).write_text(json.dumps(all_facts if len(all_facts) > 1 else next(iter(all_facts.values())),
                                              ensure_ascii=False) + "\n", encoding="utf-8", errors="backslashreplace")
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


def rules_ok(fs, checks=None):
    """{(check, id): reason} from catalog/<fs>/rule-ok.tsv (`check id reason`): what the checks of the tally rules (`tally.py elsewhere`,
    rule-check.py) find and a person accepts; `checksum` says that a case is about a wrong checksum (stale_checksums). Raises Fatal for a line without a reason, or a check that is none of `checks`."""
    p = REPO / "catalog" / fs / "rule-ok.tsv"
    out = {}
    for n, line in enumerate(p.read_text(encoding="utf-8").splitlines() if p.is_file() else []):
        if n == 0 or not line.strip() or line.startswith("#"):
            continue
        parts = [x.strip() for x in line.split("\t")]
        if len(parts) != 3 or not all(parts) or (checks and parts[0] not in checks):
            raise Fatal(f"{p.name} line {n + 1}: `check id reason`, tab-separated" + (f", check one of {', '.join(checks)}" if checks else "") + f": {line!r}")
        out[parts[0], parts[1]] = parts[2]
    return out


def own_paths(mod, folders, objects, paths):
    """The paths of the objects a build made for the case with the `folders` (fixturelib.case_folder), in the facts' `objects` (`paths`: theirs); what lies below one is the case's
    own too. The tally part's own_paths(name, objects) says it for a format whose objects are not files (LVM: the volumes and groups named
    after the case); else it is each folder of the case that has a `subject`. Empty: the case has no object of its own."""
    if hasattr(mod, "own_paths"):
        return {p for n in folders for p in mod.own_paths(n, objects)}
    return {f"/cases/{n}" for n in folders if f"/cases/{n}/subject" in paths}


def is_own(path, own):
    return path in own or any(path.startswith(p + "/") for p in own)


def elsewhere(fs, cases, build, subjects, folders, facts, rules=None):
    """({id: at}, how many cases were looked at) of the aimed cases with an object of their own (own_paths) whose rule holds on some
    other object and not on theirs: what the build made for the case is not the form. A rule about the volume says nothing here.
    `subjects`: the image's /cases/<folder>/subject paths; `folders`: whether it has anything under /cases; `facts`: a call for the
    image's facts, made only for a format with own_paths. None when nothing says which objects are a case's own (no folder under
    /cases and no own_paths): that is not the same as nothing found."""
    mod, out, looked = plugin(fs), {}, 0
    if not hasattr(mod, "own_paths"):
        if not folders:
            return None
        where = {c: [e["at"]] for c, e in cases.items() if e.get("count") and "file" not in e and e.get("at", "volume") != "volume"}   # its own when one holds
        objects = []
    else:
        have = facts() or {"volume": {}, "objects": []}
        where, objects = found_all(have, load_rules(fs) if rules is None else rules, mod.VOLUME_PREFIXES), have["objects"]
    rows = names_of(fs)
    for cid in fl.aimed_cases(build, rows):
        if where.get(cid, "volume") != "volume" and (own := own_paths(mod, fl.case_folder(build, cid, rows), objects, subjects)):
            looked += 1
            if not any(is_own(p, own) for p in where[cid]):
                out[cid] = where[cid][0]
    return out, looked


def accepted(design):
    """The design's `"accepted"`: [{"text", "reason"}], what a person accepts of what the build names."""
    out = design.get("accepted") or []
    if not all(isinstance(a, dict) and set(a) == {"text", "reason"} and all(isinstance(v, str) and v.strip() for v in a.values()) for a in out):
        raise Fatal('the design\'s "accepted" is a list of {"text", "reason"}, both filled')
    return out


def wrong_checksums(mod, facts):
    """[(place, what, facts named)] of every wrong checksum in an image's facts, by the tally part's WRONG_CHECKSUMS: rule texts that hold
    where one is wrong. `place`: the object's path, or None for a structure of the volume. A volume fact that is a list names one
    structure per entry (`inode 131`); the part's checksum_path(entry, objects) gives the path of the object it belongs to, or None."""
    path_of, out = getattr(mod, "checksum_path", lambda entry, objects: None), []
    for rule in mod.WRONG_CHECKSUMS:
        for atoms in parse(rule):
            where = evaluate_all([atoms], facts, mod.VOLUME_PREFIXES)
            text = " & ".join(("!" if neg else "") + name + (op + val if op else "") for neg, name, op, val in atoms)
            names = {a[1] for a in atoms}
            if where != "volume":
                out += [(p, text, names) for p in where or ()]
                continue
            value = facts["volume"].get(atoms[0][1]) if len(atoms) == 1 and atoms[0][2] is None else None
            out += [(path_of(x, facts["objects"]), f"{text} {x}", names) for x in value] if isinstance(value, list) else [(None, text, names)]
    return out


def about_checksums(fs):
    """The cases about a wrong checksum: a checksum check, one whose edit leaves a checksum stale, and those that rule-ok.tsv names (`checksum`)."""
    recs = casebook.cases(REPO / "catalog" / fs)
    return {c for c, r in recs.items() if (r.get("check") or {}).get("kind") == "checksum" or any(b.get("checksum") == "leave-stale" for b in r.get("build") or [])} \
        | {c for check, c in rules_ok(fs) if check == "checksum"}


def stale_checksums(fs, build, walked, about, rules=None):
    """What names each wrong checksum of the images `walked` ([(file, facts)]) that no case explains; None when the tally part names no
    WRONG_CHECKSUMS. A case explains one when the build aims at it, it is about a wrong checksum (`about`, about_checksums)
    and it is held on that same object: its own (own_paths) when it has one. For a structure of the volume its rule must name the
    fact. A case that is only held says nothing: a stale checksum makes the case of a wrong one hold."""
    mod = plugin(fs)
    if not hasattr(mod, "WRONG_CHECKSUMS"):
        return None
    rules = load_rules(fs) if rules is None else rules
    rows = names_of(fs)
    ids = [c for c in fl.aimed_cases(build, rows) if c in about]
    out = []
    for name, facts in walked:
        wrong = wrong_checksums(mod, facts) if facts else []
        if not wrong:
            continue
        paths, explained = {o["path"] for o in facts["objects"]}, []
        for c, where in found_all(facts, {c: rules[c] for c in ids if c in rules}, mod.VOLUME_PREFIXES).items():
            own = own_paths(mod, fl.case_folder(build, c, rows), facts["objects"], paths)
            if where != "volume":
                where = [p for p in where if is_own(p, own)] if own else where
            explained.append((where, own if where else set(), {a[1] for alt in parse(rules[c][0]) for a in alt}))
        for place, what, names in wrong:
            if not any(names & said and (place is None or not own or is_own(place, own)) if where == "volume" or place is None
                       else place in where or is_own(place, own) for where, own, said in explained):
                out.append(f"{name}: wrong checksum{' at ' + place if place else ''}: {what}")
    return out


def held_before(facts, rules, mod, cases, folders):
    """{id: where} of the `cases` whose rule holds on the facts of a volume before the edit that makes them: such a rule cannot tell
    whether the edit worked. `mod`: the tally part; `folders`: {id: the names of its folders under /cases}. A case with an object of its own
    (own_paths) must hold on that one: another case's object says nothing here (elsewhere does)."""
    paths, out = {o.get("path") for o in facts["objects"]}, {}
    for c, where in found_all(facts, {c: rules[c] for c in cases if c in rules}, mod.VOLUME_PREFIXES).items():
        own = own_paths(mod, folders[c], facts["objects"], paths) if where != "volume" else ()
        if own:
            where = [p for p in where if is_own(p, own)]
        if where:
            out[c] = where if where == "volume" else preferred(where, folders[c])
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["image", "fixture", "rematch", "aimed", "elsewhere", "checksums", "match", "check-rules", "facts-md", "compare"])
    ap.add_argument("args", nargs="*")
    ap.add_argument("--fs", help="the catalog; default: the first part of SLUG or of the file's name")
    ap.add_argument("--out")
    ap.add_argument("--image")
    ap.add_argument("--facts")
    ap.add_argument("--all", action="store_true", help="rematch: every tally of images/<fs>/")
    ap.add_argument("--sector-size", type=int, help="image: the disk's sector size")
    ap.add_argument("--rules", help="default: catalog/<fs>/tally-rules.tsv")
    a = ap.parse_args()
    if not a.fs and a.cmd != "compare":
        a.fs = Path(a.args[0]).name.split("-")[0] if a.args else ""
        if not (REPO / "catalog" / a.fs).is_dir() or not a.fs:
            print(f"error: --fs: {a.fs or 'nothing'!r} is no catalog", file=sys.stderr)
            return 2
    try:
        if a.cmd == "image":
            import tempfile
            use_drives_of(a.fs, a.args[0], a.sector_size)
            with tempfile.TemporaryDirectory(prefix="tally-", dir=os.environ.get("CORPUS_UNPACK_DIR")) as work:
                facts = file_facts(plugin(a.fs), raw_disk(Path(a.args[0]), None, work), [])
            text = json.dumps(facts, ensure_ascii=False, indent=1)
            if a.out:
                Path(a.out).write_text(text + "\n", encoding="utf-8", errors="backslashreplace")
                print(f"tally image: {len(facts['objects'])} objects, {len(facts['volume'])} volume facts -> {a.out}")
            else:
                sys.stdout.reconfigure(errors="backslashreplace")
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
        if a.cmd == "elsewhere":
            folder = REPO / "images" / a.fs
            tally = fl.read_json(folder / f"{a.args[0]}.tally.json")
            paths = {p for e in tally["images"] if e.get("role") == "image" for p in e.get("objects") or {}}
            build = json.loads((folder / f"{a.args[0]}.build.json").read_text(encoding="utf-8"))
            ok = rules_ok(a.fs)
            got = elsewhere(a.fs, tally["cases"], build, paths, any(p.startswith("/cases/") for p in paths), lambda: stored_walk(tally)[0][1])
            if got is None:
                print(f"elsewhere {a.args[0]}: not checked: the image has nothing under /cases, and tally_{a.fs}.py has no own_paths")
                return 0
            found = {c: at for c, at in got[0].items() if ("elsewhere", c) not in ok}
            print(f"elsewhere {a.args[0]}: {len(found)} case(s) held by another object and not by their own, of {got[1]} looked at"
                  + (f" ({', '.join(f'{c} at {at}' for c, at in found.items())})" if found else ""))
            return 1 if found else 0
        if a.cmd == "checksums":
            slug = a.args[0]
            folder, plan = REPO / "images" / a.fs, REPO / "catalog" / a.fs / "designs" / f"{slug}.json"
            texts = [x["text"] for x in accepted(json.loads(plan.read_text(encoding="utf-8")) if plan.is_file() else {})]
            if not hasattr(plugin(a.fs), "WRONG_CHECKSUMS"):
                print(f"checksums {slug}: not checked: tally_{a.fs}.py names no WRONG_CHECKSUMS")
                return 0
            got = stale_checksums(a.fs, json.loads((folder / f"{slug}.build.json").read_text(encoding="utf-8")),
                                  stored_walk(fl.read_json(folder / f"{slug}.tally.json")), about_checksums(a.fs))
            left = [x for x in got if not any(t in x for t in texts)]
            print("\n".join([f"checksums {slug}: {len(left)} wrong that no case or design expects" + (f", {len(got) - len(left)} accepted" if len(left) < len(got) else ""), *left]))
            return 1 if left else 0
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
