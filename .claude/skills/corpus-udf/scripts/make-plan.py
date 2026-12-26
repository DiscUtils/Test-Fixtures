#!/usr/bin/env python3
"""The draft fixture plan of UDF, made anew from the catalog: which fixture holds which case.

Reads catalog/udf/cases.jsonl, case-rules.tsv, designs/*.json (a designed fixture holds the cases its steps name) and fixture-plan-overrides.tsv
(`id home method note`: a home chosen by hand; home `-`: skipped, the note says why; home `+`: grouped as below, but by its field-edit
route, when the writer's route makes only the half of the case that every base has; home `=`: a design holds the case on another
volume than the record states, and the note says why the case is the same there). Writes fixture-plan.tsv (`id home method
note`, one row per live case) and fixture-plan.md. No case ID is written in this script, so it runs again after a renumbering.

Usage: make-plan.py [--catalog DIR] [--check]     --catalog: the folder with the cases.jsonl to plan from, when another branch has
                                                  the newer one; --check writes nothing and exits 1 when a file would change
Every placed case is then held against its record (`mismatches`): what the record and its bases state of revision, block size, medium,
writer and the other options of SHAPE, and what their rules say of a plain volume. A mismatch is printed, nothing is written, exit 1.

How a case gets its home, first match: a design; an override; the first of its build routes a tool of this environment has (the
pinned Linux driver and udftools, an older one, the field editor). Cases then share an image:
  - what one writer (mkudffs with the pinned driver, or one older release) makes on one shape of volume (SHAPE: block size, revision,
    medium, spare tables, start block ...; what a record does not state has mkudffs' default there), when the other options do not
    contradict each other; a case with another expected word than reads-as-valid goes with others of that word, but a state of the
    volume with such a word is alone, unless the word is read-only-only, which every case on such a volume has;
  - edits of objects (files, directories, links, streams) on one shape, those with another expected word apart, so that one bad object
    does not colour the others; no two may edit the same descriptor of the volume, nor two the root directory itself (`needs_root`: an
    edit the record makes on the root of an otherwise empty volume is made on a directory of the case's own instead);
  - field edits of the volume's own descriptors, when no two edit the same descriptor (`claims`: the resolved place, not the name) and
    all are expected to read as valid with the ordinary mount, at most VOLUME_EDITS to an image; one that is refused, warns, opens
    read-only, has no expected word yet or needs mount options of its own is an image of its own;
  - alone too: a volume edit that wipes the anchor at block 256 (a reader that looks only there would fail every other case), and an
    object edit that changes the volume's revision.
"""
import argparse
import collections
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "tools" / "corpus" / "common"))
import tally  # noqa: E402

CAT = ROOT / "catalog" / "udf"
VOLUME_EDITS = 6
OBJECTS = {"AD", "EA", "EFE", "FE", "FID", "FTYPE", "ICB", "NAME", "PERM", "STREAM", "SYMLINK", "TIME"}
# the block of a volume descriptor sequence each descriptor has as mkudffs writes it (setup_vds)
SLOTS = {"primaryVolDesc": 0, "logicalVolDesc": 1, "genericPartitionMap1": 1, "sparablePartitionMap": 1, "virtualPartitionMap": 1,
         "metadataPartitionMap": 1, "partitionDesc": 2, "unallocSpaceDesc": 3, "impUseVolDesc": 4}
OWN_MOUNT = re.compile(r"\b(?:lastblock|anchor|session|iocharset|uid|gid|umask|mode|dmode)=|\b(?:novrs|unhide|undelete|nostrict)\b")
SKIPPED = {"newfs_udf": "NetBSD", "makefs udf": "NetBSD", "netbsd": "NetBSD", "windows": "Windows", "macos": "macOS"}
GENISO_REVISION = "0x0102"                                     # genisoimage udf.c writes no other
WRITERS = ("linux", "mkudffs", "wrudf", "cdrwtool", "genisoimage")
# media whose volumes the driver refuses to write before any edit (partition access type or virtual table; mkudffs options.c)
READ_ONLY_MEDIA = ("cdr", "dvdr", "dvd", "cd", "bdr")
SIZE_MIB = {"512": 4, "1024": 6, "2048": 8, "4096": 16}


# the options that decide which volume it is, with the value a record that names none has
SHAPE = {"--blocksize": "2048", "--udfrev": "0x0201", "--media-type": "hd", "writer": "", "--spartable": "", "--packetlen": "", "--sparspace": "", "--startblock": "", "--bootarea": "",
         "--strategy": "", "--space": "unallocbitmap", "--closed": "", "--bridge": "", "--noefe": "", "volume": ""}


def shaped(opts):
    """The options with a medium for the ones that only imply it, and without those that say the default"""
    o = dict(opts)
    if o.pop("--vat", None) and "--media-type" not in o:
        o["--media-type"] = "cdr"
    if o.get("--spartable") == "2" and o.get("--blocksize", "2048") == "2048" and o.get("--media-type", "hd") == "hd":
        o["--media-type"] = "cdrw"
    if o.get("--media-type") in ("cdrw", "dvdrw"):
        for k, v in (("--spartable", "2"), ("--packetlen", "32")):
            if o.get(k) == v:
                del o[k]
    if o.get("--media-type") == "bdr":
        o.setdefault("--udfrev", "0x0250")                     # mkudffs options.c
    o.setdefault("--blocksize", "2048")
    return {k: v for k, v in o.items() if k == "--blocksize" or k not in SHAPE or v != SHAPE[k]}


def builds(r):
    b = r.get("build")
    return [x for x in (b if isinstance(b, list) else [b]) if isinstance(x, dict)]


def options(items):
    """{option: value} of the mkudffs options in a requires or options list; placeholders and mount options left out"""
    out = {}
    pairs = []
    for x in items or []:
        if isinstance(x, dict):
            if "option" in x:
                pairs.append((x["option"].split(":", 1)[-1], str(x.get("value"))) if x["option"].startswith("mkudffs:") else None)
            else:
                pairs += [(k.split(":", 1)[-1], str(v)) for k, v in x.items() if k.startswith("mkudffs:")]
        elif isinstance(x, str) and x.startswith("--") and "<" not in x:
            k, _, v = x.partition("=")
            pairs.append((k, v or "true"))
    for p in pairs:
        if p and p[0] not in ("--new-file", "--read-only") and p != ("--ad", "true") and not re.search(r"\b[A-Z]\b|[<>]", p[1]):
            out[p[0]] = revision(p[1]) if p[0] == "--udfrev" else p[1]
    return out


def revision(text):
    """2.01 or 0x0201 -> 0x0201"""
    m = re.match(r"(\d)\.(\d\d)\b", text)
    m = m or re.match(r"0x0?(\d)(\d\d)\b", text)
    return f"0x0{m[1]}{m[2]}" if m else text


def command(how):
    """The options of the first mkudffs command a text gives; a block size it calls a choice is none"""
    m = re.search(r"mkudffs((?: +--[a-z0-9-]+(?:=[^\s,;()`]+)?)+)", how)
    out = options([x.rstrip(".:") for x in m[1].split()]) if m else {}
    if out.get("--blocksize") != "2048" and re.search(r"block size[^.;]*choice", how):
        out.pop("--blocksize", None)
    if out.get("--spartable") == "true":
        out["--spartable"] = "2"
    return {k: v for k, v in out.items() if k in SHAPE or k in ("--vat", "--ad")}


def entry_form(b):
    """fe or efe when the edits name fields that only that form of file entry has at their offset, else None"""
    out = set()
    for e in b.get("edits", []):
        s, off = str(e.get("structure", "")), e.get("offset")
        if "VAT" in s:
            continue
        if s.startswith("extendedFileEntry"):
            out.add("efe")
        elif s.startswith("fileEntry") and isinstance(off, int) and off >= 64 or re.search(r"\(FE\)|\(FE, tag 261\)", s):
            out.add("fe")
    return out.pop() if len(out) == 1 else None


def edits_revision(b):
    return any("UDFRevision" in str(e.get("field")) for e in b.get("edits", []))


def rule_revision(rule, b, form=0):
    """The revision a form of a rule (the first) asks of the volume as it was formatted, or None"""
    if rule == "-" or edits_revision(b):
        return None
    touched = " ".join(str(e.get("structure")) + str(e.get("field")) for e in b.get("edits", []))
    for neg, name, op, val in tally.parse(rule)[form]:
        if neg:
            continue
        if name == "udf:lvd.revision" and op in ("=", ">=", "<="):
            return "0x0201" if op == ">=" and int(val, 0) <= 0x201 else val
        if name == "udf:lvd.revision" and op == "<" and int(val, 0) <= 0x200:
            return "0x0150"
        if (name, val) == ("udf:inode.tag", "fe") or (name == "udf:vrs.nsr" and val == "NSR02" or name == "udf:vrs.sequence" and "NSR02" in val) \
                and "NSR" not in touched or name == "udf:fsd.streams_zero" and "streamDirectoryICB" not in touched:
            return "0x0150"
    return None


def stated(r, b, rule, fresh):
    """What a record states of the volume of build `b`: its options, those of the mkudffs command its text gives when the base is a
    fresh image (`fresh`), and the revision that the form of the file entry or the rule asks for. A revision or block size that the
    record has only in its command or `options` is a choice (its needs are in `requires`), unless no rule could show that it matters"""
    needs = {**options(r.get("requires")), **options(b.get("requires"))}
    out = {**(command(str(b.get("how", ""))) if fresh else {}), **needs, **options(b.get("options"))}
    if rule != "-":
        forms = tally.parse(rule)
        sizes = [next((v for neg, n, op, v in f if (neg, n, op) == (False, "udf:vol.block_size", "=")), None) for f in forms]
        asked = {"--udfrev": {rule_revision(rule, b, i) for i in range(len(forms))}, "--blocksize": set(sizes)}
        if any((False, "udf:inode.tag", "=", "efe") in f for f in forms) and out.get("--udfrev", "") >= "0x0200":
            asked["--udfrev"].add(out["--udfrev"])
        for k, wanted in asked.items():
            if k not in needs and out.get(k) not in wanted and not (k == "--blocksize" and "--startblock" in out):   # a start block counts in them
                out.pop(k, None)
        if sizes[0]:
            out.setdefault("--blocksize", sizes[0])
    if "--udfrev" not in out:
        rev = rule_revision(rule, b) or {"fe": "0x0150", "efe": "0x0201"}.get(entry_form(b))
        if rev:
            out["--udfrev"] = rev
    first = {n: v for neg, n, _, v in tally.parse(rule)[0] if not neg} if rule != "-" else {}
    if r["id"].split("-")[1] == "SPARING" or any(n.startswith("udf:sparing.") for n in first):   # only these media have the tables
        out.setdefault("--media-type", "cdrw")
    if out.get("--media-type") in READ_ONLY_MEDIA and "udf:anchor.at_last_256" in first:
        out.setdefault("--closed", "true")
    if str(b.get("writer", "")).lower() == "genisoimage":
        out = {"writer": "genisoimage"}
    return out


def route(r, cases, made, rules, seen=()):
    """(method, build, options) of the first route this environment has, or (None, why, {}). made: {case: slug} of the designs whose
    volume the field editor makes; an edit of such a case starts from that design's volume (option `volume`)."""
    why = None
    for b in sorted(builds(r), key=lambda b: str(b.get("writer", "")).lower() == "genisoimage"):   # last: its volumes open read-only only
        base = cases.get(b.get("base"))
        opts = stated(r, b, rules.get(r["id"], "-"), base is None)
        if b.get("by") == "field-edit":
            if base and base["id"] in made:
                return "field-edit", b, {"volume": made[base["id"]]}
            if base and base["id"] not in seen:
                m, _, more = route(base, cases, made, rules, (*seen, r["id"]))
                if m is None:
                    why = why or f"field edit of {base['id']}, which this environment cannot write"
                    continue
                opts = {**more, **opts}
            return "field-edit", b, opts
        w = str(b.get("writer", "")).lower()
        other = next((v for k, v in SKIPPED.items() if w.startswith(k)), None)
        if other or w not in WRITERS:
            why = why or f"only {other or b.get('writer')} writes it"
            continue
        era = str(b.get("era", "latest"))
        return ("older " + era.split(":", 1)[-1].strip() if era.startswith("older") else "writer"), b, opts
    if why is None:
        why = "no build route in the record"
    return None, why, {}


def compatible(a, b):
    return all(a.get(k, d) == b.get(k, d) for k, d in SHAPE.items()) and all(a.get(k, v) == v for k, v in b.items())


def claims(b):
    """What a field edit of the volume takes for itself: {`main:1`, `fsd`, `lvid`, ...}; two cases with a common claim cannot share an
    image. None: an edit whose place is not known here. `main:order` (another number, order or end of the descriptors) goes with no
    other edit of that sequence; `counts` is what statfs shows, which several descriptors decide."""
    out = set()
    for e in b.get("edits", []):
        s, field = e.get("structure", ""), str(e.get("field", ""))
        text = s + " " + field
        word = s.split(" ")[0]
        if word.startswith("anchorVolDescPtr"):
            out.add("anchors")                                 # and the sequence whose extent it changes
            out |= {q + ":order" for q in ("main", "reserve") if q + "VolDescSeqExt" in field}
        elif "integrity" in text.lower() or "LVID" in text or "freeSpaceTable" in text:
            out.add("lvid")
            if re.search(r"freeSpaceTable|sizeTable|numOfPartitions|numFiles|numDirs|moved|copy", text):
                out.add("counts")
        elif re.search(r"spaceBitmapDesc|unallocSpaceEntry|space bitmap|unallocated space entry|allocation extent descriptor \d+ of the unalloc", text):
            out |= {"space", "counts"}
        elif word.startswith("sparing"):
            out.add("sparing")
        elif re.search(r"volStructDesc|NSRDesc|ExtendedAreaDesc", word) or re.match(r"sector \d+ of the volume", s):
            out.add("vrs")
        elif word.startswith("fileSetDesc"):
            out.add("fsd")
        elif "volume descriptor" in s or word in SLOTS or word == "tag" or re.search(r"copy at block \d+", s):
            seq = "reserve" if "reserve" in s else "main"
            m = re.search(r"at position (\d+)", s)
            slot = int(m[1]) if m else 1 if word == "tag" and "LVD" in s else SLOTS.get(word)
            if slot is None or SLOTS.get(word) not in (None, slot) or slot > 4 or word in ("genericDesc", "volDescPtr", "terminatingDesc") or " copy " in s:
                out.add(seq + ":order")
                if re.search(r"copy at block", s):
                    out.add("anchors")
                continue
            out.add(f"{seq}:{slot}")
            if re.search(r"[sS]paringTab|packetLength", field):   # which tables there are decides every edit of a table
                out.add("sparing")
            if re.search(r"partitionContentsUse|phd\.|partitionLength|partitionStart|mapTable|numPartitionMaps|partitionNum", field):
                out.add("counts")
        elif re.match(r"(extended)?[fF]ile(Entry|IdentDesc)|allocation descriptors", s):
            out.add("root" if re.search(r"path / ", s + " ") else "files")
        else:
            return None
    return out or None


def wipes_first_anchor(b):
    """The edit leaves no anchor at block 256"""
    return any(re.match(r"anchorVolDescPtr at the sector 256\b", str(e.get("structure"))) and str(e.get("field")).startswith("whole descriptor")
               for e in b.get("edits", []))


def edits_root(b):
    return any(re.search(r"path /(?=[ ,)]|$)|director(?:y|ies) /(?=[ ,)]|$)|root directory", str(e.get("structure", ""))) for e in b.get("edits", []))


def needs_root(r, rule):
    """The case is about the root directory itself, not only made on it"""
    return re.search(r"udf:inode\.root|udf:sys\.root", rule) is not None or re.search(r"\broot(?:'s| EFE| FE| ICB)|in the root\b", r["scenario"]) is not None


def meet(a, b):
    """Whether two sets of claims exclude each other"""
    return bool(a & b) or any(q + ":order" in x and any(c.startswith(q + ":") for c in y) for q in ("main", "reserve") for x, y in ((a, b), (b, a)))


def own_mount(b, r):
    """The case is read with mount options of its own"""
    said = json.dumps([r.get("requires"), b.get("requires"), b.get("options"), r["expected"].get("logical_effect"), r.get("scenario")])
    return OWN_MOUNT.search(said) is not None


def label(opts):
    if "volume" in opts:
        return opts["volume"]
    if "writer" in opts:
        return "udf-2k-" + opts["writer"]
    bs = opts.get("--blocksize", "2048")
    rev = opts.get("--udfrev", "").replace("0x0", "").replace("0x", "")
    out = ["udf", {"512": "512", "1024": "1k", "2048": "2k", "4096": "4k"}.get(bs, "2k")]
    if rev and rev != "201":
        out.append("r" + rev)
    for k, v in opts.items():
        if k in ("--media-type", "--space") and v not in ("hd", "unallocbitmap"):
            out.append(v)
        elif k == "--spartable":
            out.append("sparable")
        elif k == "--ad" and v != "inicb":
            out.append("ad" + v)
        elif k in ("--strategy", "--startblock", "--packetlen", "--sparspace") and (k, v) != ("--packetlen", "32"):
            out.append(k.strip("-").replace("startblock", "start").replace("strategy", "strat").replace("packetlen", "packet").replace("sparspace", "spare") + v)
        elif k in ("--closed", "--bootarea"):
            out.append("closed" if k == "--closed" else v)
    return "-".join(out)


def load(folder):
    recs = [json.loads(x) for x in (folder / "cases.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()]
    live = [r for r in recs if r["status"] != "retired"]
    return live, {r["id"]: r for r in live}


SHORTER = (("-read-only-only", "-ro"), ("-uses-redundant-copy", "-redundant"), ("-warn-continue", "-warn"), ("-past-", "-"), ("-objects-edit", "-objects"),
           ("-vat-extent-vat", "-vat-extent"), ("-refuses-objects", "-objects"))


def short(slug, number=""):
    """The slug with its number, in at most the 40 characters new-fixture.py takes: words are shortened one kind after the other."""
    for a, b in SHORTER:
        if len(slug + number) > 40:
            slug = slug.replace(a, b)
    if len(slug + number) > 40:
        raise SystemExit(f"make-plan: no short form of the slug {slug}{number}")
    return slug + number


def plan(folder):
    live, cases = load(folder)
    rules = {c: x[0] for c, x in tally.load_rules("udf").items()}
    rows, fixtures, made, chosen = {}, {}, {}, set()

    def put(cid, home, method, note=""):
        rows[cid] = (home, method, note)

    def fixture(slug, **kw):
        fixtures.setdefault(slug, {"opts": {}, "purpose": "", "state": "", "built": False}).update(kw)

    for p in sorted((CAT / "designs").glob("*.json")):
        d = json.loads(p.read_text(encoding="utf-8"))
        fixture(d["slug"], opts=options(d["configuration"].get("format")) if "genisoimage" not in d["configuration"]["format"] else {"writer": "genisoimage"}, purpose=d.get("purpose", "").split(":")[0], designed=True,
                mount=d["configuration"].get("mount"), size=d["configuration"].get("size"))
        booted = max((n for n, s in enumerate(d["steps"]) if s.get("where") != "host"), default=0) if d.get("writers") else 0   # an edit before is of that writer's volume
        by_edit = {c for s in d["steps"][booted:] if s.get("argv") and s["argv"][0] in ("$UDFEDIT", "$POKE") and s["argv"][2:3] != ["show"] for c in s.get("case") or []}
        old = d.get("writers") or {}
        plain = f"older linux v{old['linux']}" if "linux" in old else f"older mkudffs {old['udftools']}" if "udftools" in old else "writer"
        for s in (d.get("source") or []) + d["steps"]:
            for c in s.get("case") or []:
                if c in cases and c not in rows:
                    put(c, d["slug"], "field-edit" if c in by_edit else plain)
                    if d["configuration"].get("read_only"):
                        made[c] = d["slug"]
    p = CAT / "fixture-plan-overrides.tsv"
    edited, excused = set(), set()
    for line in p.read_text(encoding="utf-8").splitlines()[1:] if p.is_file() else []:
        cid, home, method, note = (line.split("\t") + ["", "", ""])[:4]
        if home == "+":
            edited.add(cid)
            continue
        if home == "=":
            excused.add(cid)
            continue
        if cid in cases and cid not in rows:
            put(cid, home, method, note)
            if home != "-":
                fixture(home)
                chosen.add(home)
    open_groups = []                                           # [slug, options, members, kind, spans]
    names = collections.Counter()

    def unique(slug):
        while True:
            names[slug] += 1
            name = short(slug, "" if names[slug] == 1 else f"-{names[slug]}")
            if name not in fixtures:
                return name

    def join(r, kind, method, opts, base, sp=frozenset(), limit=10 ** 6, note="", state=""):
        for g in open_groups:
            if g[3] != kind or len(g[2]) >= limit or not compatible(g[1], opts):
                continue
            if meet(sp, g[4]):
                continue
            g[1].update(opts)
            break
        else:
            g = [None, dict(opts), [], kind, set()]
            open_groups.append(g)
        g[2].append((r["id"], method, note))
        g[4] |= sp
        g[0] = g[0] or base
        if state:
            fixtures.setdefault(id(g), {})["state"] = state

    for r in live:
        if r["id"] in rows:
            continue
        rule = rules.get(r["id"], "-")
        method, b, opts = route(dict(r, build=[x for x in builds(r) if x.get("by") == "field-edit"]) if r["id"] in edited else r, cases, made, rules)
        if method is None:
            put(r["id"], "-", "skipped", b)
            continue
        feature = r["feature"].split("-")[-1]
        word = r["expected"].get("reader")
        how = str(b.get("how", ""))
        opts = opts if "volume" in opts else shaped(opts)
        good = word == "reads-as-valid"
        tone = "" if good else "refused" if word == "error-on-access" else "open" if word == "unobserved" else str(word)
        state = "" if good else str(word)
        if method.startswith("older"):
            join(r, (method, tone), method, opts, "past-" + re.sub(r"[^a-z0-9]+", "-", method[6:].lower().replace("linux v", "linux ")) + ("-" + tone if tone else ""), state=state)
        elif method == "writer" and feature not in OBJECTS and word not in ("reads-as-valid", "read-only-only"):
            join(r, ("volume", r["id"]), method, opts, feature.lower() + "-" + tone, limit=1, state=state, note="alone: the word is the whole volume's")
        elif method == "writer":
            crash = re.search(r"power|crash|unclean|not unmount|without unmount", how) is not None
            join(r, ("writer", tone, r["id"] if crash else ""), method, opts, "crash" if crash else tone, state="left open" if crash else state)
        elif feature in OBJECTS or claims(b) == {"files"}:
            alone = not good and word not in ("error-on-access", "unobserved", "read-only-only") or edits_revision(b)
            shared = {c for c in claims(b) or () if c not in ("files", "root", "counts")}
            note = "alone: it changes the volume's revision" if edits_revision(b) else ""
            if edits_root(b) and needs_root(r, rule):
                shared.add("root")
            elif edits_root(b):
                note = note or "made on a directory of the case's own, not on the root"
            join(r, ("objects", tone, r["id"] if alone else ""), method, opts, "objects-edit" + ("-" + tone if tone else ""), shared, note=note, state=state)
        else:
            sp = claims(b)
            if good and sp and not own_mount(b, r) and not wipes_first_anchor(b):
                join(r, ("volume", "edit"), method, opts, "volume-edit", sp, VOLUME_EDITS)
            else:
                join(r, ("volume", r["id"]), method, opts, feature.lower() + ("-edit" if good else "-" + str(word)), limit=1, state="" if good else str(word),
                     note="alone: no expected word yet" if word == "unobserved" else "alone: the word is the whole volume's" if not good
                     else "alone: a reader that looks only at block 256 finds no volume" if wipes_first_anchor(b)
                     else "alone: mount options of its own" if sp else "alone: the place of an edit is not resolved")
    for g in sorted(open_groups, key=lambda g: -len(g[2])):
        base = label(g[1]) + ("-" + g[0] if g[0] else "")
        if base == "udf-2k":
            base = "udf-2k-writer"
        slug = unique(base if base.count("-") > 1 else base + "-default")    # new-fixture.py wants three parts
        fixture(slug, opts=g[1], state=(fixtures.get(id(g)) or {}).get("state", ""))
        for cid, method, note in g[2]:
            put(cid, slug, method, note)
    for k in [k for k in fixtures if not isinstance(k, str)]:
        del fixtures[k]
    for r in live:                                             # the homes chosen by hand have the shape their cases ask for
        home, method, note = rows[r["id"]]
        f = fixtures.get(home, {})
        if home in chosen:
            opts = route(r, cases, made, rules)[2]
            f["opts"] = {**f["opts"], **(opts if "volume" in opts else shaped(opts))}
            word = r["expected"].get("reader")
            if word != "reads-as-valid" and word not in f["state"].split(", "):
                f["state"] = ", ".join(x for x in (f["state"], word) if x)
    for r in live:                                             # a word the volume has without the edit proves nothing of the edit
        home, method, note = rows[r["id"]]
        o = fixtures.get(home, {}).get("opts", {})
        if method == "field-edit" and r["expected"].get("reader") == "read-only-only" and refuses_writes(o):
            put(r["id"], home, method, "; ".join(x for x in (note, "the volume is read-only before the edit too: the word is no proof of the edit") if x))
    return live, cases, rules, rows, fixtures, excused


def refuses_writes(opts):
    o = shaped(opts)
    return o.get("--media-type") in READ_ONLY_MEDIA or o.get("--udfrev", SHAPE["--udfrev"]) > "0x0201"


def mismatches(live, cases, rules, rows, fixtures, excused):
    """[(case, home, what the record states, what the fixture has)]"""
    out = []

    def chain(r, b, seen=()):
        """[(record, build)] from the case down to the volume that a writer makes, by first routes"""
        base = cases.get(b.get("base")) if b.get("by") == "field-edit" else None
        if not base or base["id"] in seen:
            return [(r, b)]
        first = next((x for x in builds(base) if x.get("by") == "field-edit" or str(x.get("writer", "")).lower() in WRITERS), None)
        return [(r, b)] + (chain(base, first, (*seen, r["id"])) if first else [])

    for r in live:
        home, method, _ = rows[r["id"]]
        if home == "-" or r["id"] in excused:
            continue
        f = fixtures[home]
        o = f["opts"]
        volume = o.get("volume")
        o = shaped(fixtures[volume]["opts"]) if volume else shaped(o)
        have, formatted = {k: o.get(k, d) for k, d in SHAPE.items()}, None
        if have["--media-type"] in ("cdrw", "dvdrw"):          # what shaped() left out
            have.update({"--spartable": have["--spartable"] or "2", "--packetlen": have["--packetlen"] or "32"})
        if have["writer"]:
            have["--udfrev"] = GENISO_REVISION
        made = CAT.parents[1] / "images" / "udf" / f"{volume or home}.tally.json"
        if (f.get("designed") or volume) and made.is_file():   # the editor may have changed the revision after the format
            formatted = have["--udfrev"]
            have["--udfrev"] = f"0x{json.loads(made.read_text(encoding='utf-8'))['images'][0]['volume']['udf:lvd.revision']:04x}"
        tries = []
        for b in builds(r):
            edit = b.get("by") == "field-edit"
            era = str(b.get("era", "latest"))
            if edit != (method == "field-edit") and not f.get("designed") or not edit and (
                    str(b.get("writer", "")).lower() not in WRITERS or method.startswith("older") != era.startswith("older")):
                continue
            bad = []
            for x, y in chain(r, b):
                want = stated(x, y, rules.get(x["id"], "-"), cases.get(y.get("base")) is None)
                if "--vat" in want:
                    want.setdefault("--media-type", "cdr")
                want = {k: v for k, v in want.items() if k in SHAPE}
                for k, v in want.items():
                    if (k, v, have["--spartable"]) == ("--media-type", "hd", "2"):
                        continue                               # the same volume by its other name
                    low = k == "--udfrev" and x is not r and "--udfrev" not in options(y.get("options"))
                    if have[k] != v and (k, v) != ("--udfrev", formatted) and not (low and (have[k] < "0x0200") == (v < "0x0200")):
                        bad.append(f"{x['id']} {k}={v}, the fixture {have[k] or 'none'}")
                if x is r or not edits_revision(b):
                    known = {"udf:lvd.revision": int(have["--udfrev"], 0), "udf:inode.tag": "fe" if have["--udfrev"] < "0x0200" else "efe",
                             "udf:vrs.nsr": "NSR02" if have["--udfrev"] < "0x0200" else "NSR03"}
                    known["udf:map.virtual"] = 1 if have["--media-type"] in ("cdr", "dvdr", "bdr") else None
                    text = " ".join(str(e.get("structure")) + str(e.get("field")) for e in b.get("edits", []))
                    if edits_revision(b) or "NSR" in text or re.search(r"tagIdent|fileEntry \(the copy", text) or "volStructDesc" in text:
                        known = {k: v for k, v in known.items() if k == "udf:map.virtual"}
                    if "whole map" in text or f.get("designed"):
                        known.pop("udf:map.virtual", None)
                    if method == "writer" or f.get("designed"):
                        known.pop("udf:inode.tag", None)
                    rule = rules.get(x["id"], "-")
                    if rule != "-" and not any(all(tally.atom_holds(a, known) for a in alt if a[1] in known) for alt in tally.parse(rule)):
                        bad.append(f"{x['id']} rule {rule}, the fixture {have['--udfrev']} on {have['--media-type']}")
            tries.append(bad)
        if not tries:
            out.append((r["id"], home, f"no build route of the record is `{method}`"))
        elif all(tries):
            out.append((r["id"], home, "; ".join(tries[0])))
    return out


def render(live, rows, fixtures):
    order = [r["id"] for r in live]
    tsv = "id\thome\tmethod\tnote\n" + "".join("\t".join((c, *rows[c])) + "\n" for c in order)
    by = collections.defaultdict(list)
    for c in order:
        by[rows[c][0]].append(c)
    held = {s: by[s] for s in fixtures if by.get(s)}
    placed = sum(map(len, held.values()))
    methods = collections.Counter(re.sub(r"^older .*", "older writer", rows[c][1]) for c in order if rows[c][0] != "-")
    out = ["# UDF fixture plan (draft)", "",
           "Generated by `.claude/skills/corpus-udf/scripts/make-plan.py` from the case records, the designs and "
           "`fixture-plan-overrides.tsv`; do not edit by hand. The script's header says how cases are grouped. Each live case has one "
           "home in [fixture-plan.tsv](fixture-plan.tsv); a case may be held by other fixtures too, which their tallies show.", "",
           "## Totals", "",
           f"- **{len(held)} fixtures**, {sum(1 for s in held if fixtures[s].get('designed'))} of them designed; {sum(1 for v in held.values() if len(v) == 1)} hold a single case.",
           f"- **{placed} cases placed**, **{len(by.get('-', []))} skipped**, {len(order)} in all.",
           "- Methods: " + ", ".join(f"{k} {v}" for k, v in methods.most_common()) + ".", "",
           "Image sizes are the disk's; an image is stored as VHDX and holds little data. A reader test mounts with the block size given "
           "(`bs=`), and with `session=`, `anchor=` or `lastblock=` where a case names them.", "",
           "## Fixtures", "", "| Slug | Format | State | Disk MiB | Cases | IDs |", "|---|---|---|---|---|---|"]
    for s in sorted(held, key=lambda s: (not fixtures[s].get("designed"), -len(held[s]), s)):
        f = fixtures[s]
        opts = f.get("opts") or {}
        fmt = f"the volume of {opts['volume']}, edited" if "volume" in opts else " ".join(k if v == "true" else f"{k}={v}" for k, v in sorted(opts.items()) if k not in ("--utf8", "--label", "--uuid")) or "defaults"
        size = str(f.get("size") or SIZE_MIB.get(opts.get("--blocksize", "2048"), 8)).rstrip("M")
        out.append(f"| `{s}` | `{fmt}` | {f.get('state') or ''} | {size} | {len(held[s])} | {', '.join(held[s])} |")
    out += ["", "## Skipped", "", "| Case | Reason |", "|---|---|"]
    out += [f"| {c} | {rows[c][2]} |" for c in by.get("-", [])]
    return tsv, "\n".join(out) + "\n", held, placed


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--catalog", type=Path, default=CAT)
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    live, cases, rules, rows, fixtures, excused = plan(a.catalog)
    wrong = mismatches(live, cases, rules, rows, fixtures, excused)
    for cid, home, what in wrong:
        print(f"{cid}\t{home}\t{what}")
    if wrong:
        print(f"make-plan: {len(wrong)} cases on a volume their record does not ask for; nothing written")
        return 1
    tsv, md, held, placed = render(live, rows, fixtures)
    stale = False
    for name, text in (("fixture-plan.tsv", tsv), ("fixture-plan.md", md)):
        p = CAT / name
        if not p.is_file() or p.read_text(encoding="utf-8") != text:
            stale = True
            if not a.check:
                p.write_text(text, encoding="utf-8", errors="backslashreplace", newline="\n")
    print(f"make-plan: {len(held)} fixtures, {placed} cases placed, {len(live) - placed} skipped{' (stale)' if stale and a.check else ''}")
    return 1 if a.check and stale else 0


if __name__ == "__main__":
    sys.exit(main())
