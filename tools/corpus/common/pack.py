#!/usr/bin/env python3
"""Plan the packing of a catalog into fixtures (corpus-build section 1; DESIGN.md, Phase 2, "Packing"): greedy placement of the live
records, written to catalog/<fs>/packing.json.

Usage:
    python tools/corpus/common/pack.py --catalog catalog/<fs> [--out catalog/<fs>/packing.json] [--size auto]
           [--format-tool mkfs.ext4] [--base FILE] [--own-areas a,b,...] [--cases ID,...] [--check]

--cases ID,... packs only those records (a pilot); the plan then goes to catalog/<fs>/packing-pilot.json unless --out says
otherwise, until the full packing.json exists.

Items. Every live record (status not retired, not-relevant or could-not-trigger) of cases.jsonl gives one item per variant index:
item k holds value k of each of its `variants` (the last value once a list runs out), so every value appears in some fixture. A
`{"setting"}` variant adds `{"option": <setting>, "value": <value>}` (a mount setting `{"mount": <value>}`) to the item's requires;
a `{"prose"}` variant is a choice the trigger makes: its value is kept in the fixture's `variants` only when it names a value of
the fixture's configuration (`1024` with `-b 1024`), and left out when it names none. A `{"see"}` variant only points at other
cases (record-format section 6) and gives no item. The item's lists are the default route's own `requires`/`excludes` when it has
them, else the case's, plus the default-route lists of a `{"case"}` entry's case (one level). Every invariant of invariants.jsonl
gives one item per element of its `break`, with the lists of the case its element names as `base` (when that is a case ID).

Placement, in catalog order (cases, then invariants): an item joins the first fixture it clashes with nothing on, else opens one.
An item clashes with a fixture when
  * its requires conflict with the fixture's (record-format section 6: the same key and name before `=` with another value, or
    `name` against `^name`), or its excludes hit a fixture setting, or the fixture's excludes hit its requires (`*` is any value).
    An option that takes one value conflicts on any other value: one whose token is a number (`-b 4096`, `-I 256`, `64M`), or a
    key named in --single (`mkfs.ext4:-T,mkfs.ext4:-L`); the other options are lists of names (`-O`, `-E`, mount);
  * its `files` or `device` differ, or its era differs (`latest` against an `older:` route, or two older eras);
  * the fixture already holds an item of the same record;
  * either is alone: an invariant break element, a case expected to be refused or repaired (a reader word other than
    reads-as-valid / unobserved, a checker word other than no-change / unobserved), or a case of an area in --own-areas (state and
    core-structure cases: journal, superblock, allocation maps). Each alone item gets a fixture of its own.
--base FILE is a JSON list of requires entries every fixture gets unless one of its items conflicts with it (the explicit
format-time settings of environments.md: block size, inode size). --size is `auto` by default: prepare picks the smallest
size that keeps the configuration; give a size only for a case that needs more. --own-areas, --single, --base, --size and --format-tool are kept
in packing.json and reused from there when not given.

Output: packing.json {"schema": "packing/1", "format", "size", "format_tool", "own_areas", "base", "fixtures": [...]}, each fixture
{"slug", "kind" (shared | own), "why_own", "era", "requires", "excludes", "configuration" {"size", "format", "mount"}, "cases",
"variants" {ID: {"<prose or setting>": value}}}. `configuration.format` is the format tool and its options from the requires of that
tool (repeated options comma-joined, as mke2fs -O and -E take them); `mount` the mount options. Slugs follow the slug rule of
fixture.md, `<fs>-<configuration>-<content>`: the configuration word is the block size (`4k` for `-b 4096`, `def` without `-b`),
with `-c<N>` from the second configuration of the same block size on; the content is `files` for a shared fixture (`-2`, `-3` when
one configuration has more) and `<id tail>[-v<k>]` for an own one; at most 40 characters. A slug already in the previous
packing.json for the same key is kept, so a rerun does not rename.

--groups FILE packs a hand-picked sample (a JSON object {name: {"cases": [ID, ...], "requires": [...], "size": "64M"}}; only
"cases" is required): the cases of all groups are packed, items of different groups clash, and each group's `requires` (a label, a
UUID, a block size) are added to every item of the group. Only the first variant value of each record (k = 0) is packed; the others
are listed under `variants_left_out`. A shared fixture of a group is named `<fs>-<configuration>-<name>` and keyed `group <name>`,
and `size` sets its configuration's size. --out is required with --groups. --check writes nothing and exits 1 when the file would change. Prints one line. Exit 0, 1 (--check: stale), 2 on
bad input. Python 3.9+, standard library only.
"""
import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fixturelib as fl  # noqa: E402

DEAD = ("retired", "not-relevant", "could-not-trigger")
VALID_READER = ("reads-as-valid", "unobserved")
VALID_CHECKER = ("no-change", "unobserved")


class Fatal(Exception):
    pass


def read_jsonl(path):
    if not path.is_file():
        return []
    out = []
    for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if line.strip():
            try:
                out.append(json.loads(line))
            except json.JSONDecodeError as e:
                raise Fatal(f"{path}:{n}: {e}")
    return out


def routes(rec):
    b = rec.get("build")
    return [x for x in (b if isinstance(b, list) else [b]) if isinstance(x, dict)]


def lists_of(rec):
    """(requires, excludes) of a record's default route: the route's own lists, else the case's."""
    r = routes(rec)
    d = r[0] if r else {}
    req = d["requires"] if isinstance(d.get("requires"), list) else rec.get("requires") or []
    exc = d["excludes"] if isinstance(d.get("excludes"), list) else rec.get("excludes") or []
    return [e for e in req if isinstance(e, dict)], [e for e in exc if isinstance(e, dict)]


SINGLE = set()  # option keys that take one value (from --single), besides those whose values are numbers
NUMBER = re.compile(r"^[0-9]+[kKmMgGtT]?$")


def key_of(e):
    """(key, token name, token) of a requires/excludes entry, or None for a {"case"} entry. An option that takes one value (a
    number such as `-b 4096`, or a key in --single) has the empty name, so any two of its values conflict."""
    if "mount" in e:
        tok = str(e["mount"])
        return "mount", tok.split("=", 1)[0].lstrip("^"), tok
    if "option" in e:
        tok = str(e.get("value", ""))
        if e["option"] in SINGLE or NUMBER.match(tok):
            return str(e["option"]), "", tok
        return str(e["option"]), tok.split("=", 1)[0].lstrip("^"), tok
    return None


def requires_conflict(a, b):
    ka, kb = key_of(a), key_of(b)
    if not ka or not kb or ka[0] != kb[0] or ka[1] != kb[1]:
        return False
    return ka[2] != kb[2]


def excludes_hit(exc, req):
    ke, kr = key_of(exc), key_of(req)
    if not ke or not kr or ke[0] != kr[0]:
        return False
    return ke[2] == "*" or ke[2] == kr[2]


def clash_settings(req, exc, freq, fexc):
    return (any(requires_conflict(a, b) for a in req for b in freq) or any(excludes_hit(x, r) for x in exc for r in freq)
            or any(excludes_hit(x, r) for x in fexc for r in req))


def era_of(rec):
    r = routes(rec)
    return str((r[0] if r else {}).get("era") or "latest")


def words(v):
    if isinstance(v, str):
        return {v}
    if isinstance(v, dict):
        return {v["action"]} if isinstance(v.get("action"), str) else set()
    if isinstance(v, list):
        return set().union(*(words(x) for x in v)) if v else set()
    return set()


def dedup(entries):
    seen, out = set(), []
    for e in entries:
        k = json.dumps(e, sort_keys=True)
        if k not in seen:
            seen.add(k)
            out.append(e)
    return out


UNBUILDABLE = []   # items left out because the format's plugin says their configuration cannot be built
PLUGIN_CHECK = None


def unbuildable(requires):
    """The plugin's CONFIG_PROBLEM(requires) -> reason or None (a format rule, e.g. ext4's inode size above the block size)."""
    return PLUGIN_CHECK(requires) if PLUGIN_CHECK else None


LEFT_OUT = []      # variant values a --groups sample does not pack (k > 0)


def make_items(cases, invariants, own_areas, only=None, groups=None):
    by_id = {c.get("id"): c for c in cases}
    group_of = {cid: name for name, g in (groups or {}).items() for cid in g["cases"]}
    items = []
    for rec in cases:
        if rec.get("status") in DEAD or not isinstance(rec.get("id"), str) or (only is not None and rec["id"] not in only):
            continue
        req, exc = lists_of(rec)
        for e in [e for e in req if "case" in e]:
            base = by_id.get(e["case"])
            if base is not None:
                breq, bexc = lists_of(base)
                req, exc = req + [x for x in breq if "case" not in x], exc + bexc
        req = [e for e in req if "case" not in e]
        variants = [v for v in rec.get("variants") or []
                    if isinstance(v, dict) and "see" not in v and isinstance(v.get("values"), list) and v["values"]]
        exp = rec.get("expected") if isinstance(rec.get("expected"), dict) else {}
        obs = exp.get("observed") if isinstance(exp.get("observed"), dict) else {}
        reader = words(obs.get("reader", exp.get("reader")))
        checker = words(obs.get("checker", exp.get("checker")))
        why = None
        if reader - set(VALID_READER) or checker - set(VALID_CHECKER):
            why = "refused or repaired: its observation would cover another case's"
        elif rec.get("area") in own_areas:
            why = f"state or core structure (area {rec.get('area')})"
        group = group_of.get(rec["id"])
        greq = [e for e in groups[group].get("requires") or [] if isinstance(e, dict)] if group else []
        for k in range(max([len(v["values"]) for v in variants] or [1])):
            if group and k > 0:
                LEFT_OUT.append({"id": rec["id"], "k": k})
                continue
            # a group's own setting wins over the record's value of the same option (a placeholder such as `-E encoding`)
            ireq, chosen, prose = [e for e in req if not any(requires_conflict(e, g) for g in greq)] + greq, {}, {}
            for v in variants:
                val = str(v["values"][min(k, len(v["values"]) - 1)])
                if "setting" in v:
                    ireq.append({"mount": val} if v["setting"] == "mount" else {"option": v["setting"], "value": val})
                    chosen[str(v["setting"])] = val
                else:
                    prose[str(v.get("prose"))] = val  # kept in the plan only when it names a value of the fixture's configuration
            why_not = unbuildable(dedup(ireq))
            if why_not:
                UNBUILDABLE.append({"id": rec["id"], "k": k, "variant": chosen, "why": why_not})
                continue
            if group:  # the group's settings also win over a setting variant's value
                ireq = [e for e in ireq if e in greq or not any(requires_conflict(e, g) for g in greq)]
            items.append({"id": rec["id"], "k": k, "requires": dedup(ireq), "excludes": dedup(exc), "era": era_of(rec),
                          "files": json.dumps(rec.get("files"), sort_keys=True), "device": json.dumps(rec.get("device"), sort_keys=True),
                          "why_own": why, "variant": chosen, "prose": prose, "group": group})
    for rec in invariants:
        if rec.get("status") in DEAD or not isinstance(rec.get("id"), str) or (only is not None and rec["id"] not in only):
            continue
        br = rec.get("break")
        elements = [x for x in (br if isinstance(br, list) else [br]) if isinstance(x, dict)] or [{}]
        for k, el in enumerate(elements):
            base = by_id.get(el.get("base"))
            req, exc = lists_of(base) if base else ([], [])
            items.append({"id": rec["id"], "k": k, "requires": [e for e in req if "case" not in e], "excludes": exc,
                          "era": era_of(base) if base else "latest", "files": "null", "device": "null",
                          "why_own": "invariant break element: a state of its own", "variant": {}, "prose": {},
                          "group": group_of.get(rec["id"])})
    return items


def place(items, base):
    fixtures = []
    for it in items:
        target = None
        if it["why_own"] is None:
            for f in fixtures:
                if f["why_own"] is None and f["era"] == it["era"] and f["files"] == it["files"] and f["device"] == it["device"] \
                        and f["group"] == it.get("group") and it["id"] not in f["ids"] \
                        and not clash_settings(it["requires"], it["excludes"], f["requires"], f["excludes"]):
                    target = f
                    break
        if target is None:
            target = {"why_own": it["why_own"], "era": it["era"], "files": it["files"], "device": it["device"], "ids": [],
                      "items": [], "requires": [], "excludes": [], "group": it.get("group")}
            fixtures.append(target)
        target["ids"].append(it["id"])
        target["items"].append(it)
        target["requires"] = dedup(target["requires"] + it["requires"])
        target["excludes"] = dedup(target["excludes"] + it["excludes"])
    for f in fixtures:
        extra = [b for b in base if not clash_settings([b], [], f["requires"], f["excludes"])
                 and not any(key_of(b) and key_of(r) and key_of(b)[:2] == key_of(r)[:2] for r in f["requires"])]
        f["requires"] = dedup(extra + f["requires"])
    return fixtures


def configuration(requires, size, tool):
    fmt, mount, order = [tool], [], {}
    for e in requires:
        if "mount" in e:
            mount.append(str(e["mount"]))
        elif str(e.get("option", "")).startswith(tool + ":"):
            opt = e["option"][len(tool) + 1:]
            if opt == "env":
                continue
            order.setdefault(opt, []).append(str(e.get("value", "")))
    for opt, vals in order.items():
        vals = [v for v in vals if v != ""]
        fmt += [opt] + ([",".join(vals)] if vals else [])
    return {"size": size, "format": fmt, "mount": mount}


def signature(f):
    return json.dumps([sorted(json.dumps(e, sort_keys=True) for e in f["requires"]),
                       sorted(json.dumps(e, sort_keys=True) for e in f["excludes"]), f["era"], f["files"], f["device"]])


def size_word(requires, tool):
    """The configuration word of the slug rule (fixture.md section 1): the block size in KiB (`-b 4096` is `4k`), `def` when the
    format command leaves it to the tool's default."""
    b = next((str(e.get("value")) for e in requires if e.get("option") == f"{tool}:-b"), "")
    return f"{int(b) // 1024}k" if b.isdigit() and int(b) >= 1024 else (f"{b}b" if b.isdigit() else "def")


def slugs(fixtures, fs, previous, tool):
    prev = {}
    for p in previous:
        if isinstance(p, dict) and isinstance(p.get("slug"), str) and isinstance(p.get("key"), str):
            prev[p["key"]] = p["slug"]
    configs, words, shared_n, taken = {}, {}, {}, set(prev.values())
    out = []
    for f in fixtures:
        sig = signature(f)
        if sig not in configs:
            w = size_word(f["requires"], tool)
            words[w] = words.get(w, 0) + 1
            configs[sig] = w + (f"-c{words[w]}" if words[w] > 1 else "")
        word = configs[sig]
        if f["why_own"] is None and f.get("group"):
            g = f["group"]
            shared_n[g] = shared_n.get(g, 0) + 1
            key = f"group {g}" + (f" {shared_n[g]}" if shared_n[g] > 1 else "")
            fresh = f"{fs}-{size_word(f['requires'], tool)}-{g}" + (f"-{shared_n[g]}" if shared_n[g] > 1 else "")
        elif f["why_own"] is None:
            shared_n[sig] = shared_n.get(sig, 0) + 1
            key = f"shared {sig} {shared_n[sig]}"
            fresh = f"{fs}-{word}-files" + (f"-{shared_n[sig]}" if shared_n[sig] > 1 else "")
        else:
            it = f["items"][0]
            key = f"own {it['id']} {it['k']}"
            tail = re.sub(r"[^a-z0-9]+", "-", it["id"].lower())
            tail = tail[len(fs) + 1:] if tail.startswith(fs + "-") else tail
            fresh = f"{fs}-{word}-{tail}" + (f"-v{it['k']}" if it["k"] else "")
        slug = prev.get(key)
        if slug is None:
            slug = fresh[:40].rstrip("-")
            while slug in taken:
                slug = slug[:37].rstrip("-") + f"-{len(taken) % 100}"
        taken.add(slug)
        out.append((key, slug))
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--catalog", required=True)
    ap.add_argument("--out")
    ap.add_argument("--size")
    ap.add_argument("--format-tool")
    ap.add_argument("--base")
    ap.add_argument("--own-areas")
    ap.add_argument("--single")
    ap.add_argument("--cases", help="pack only these IDs (comma-separated; a pilot); --out then defaults to packing-pilot.json")
    ap.add_argument("--groups", help="JSON file {name: {cases, requires?, size?}}: a hand-picked sample, one fixture per group")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--no-plugin", action="store_true", help="skip the format plugin's CONFIG_PROBLEM check (tests)")
    a = ap.parse_args()
    cat = Path(a.catalog)
    only = {x.strip() for x in a.cases.split(",") if x.strip()} if a.cases is not None else None
    groups = None
    if a.groups:
        if not a.out:
            print("error: --groups needs --out", file=sys.stderr)
            return 2
        try:
            groups = json.loads(Path(a.groups).read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as e:
            print(f"error: --groups: {e}", file=sys.stderr)
            return 2
        if not isinstance(groups, dict) or not all(isinstance(g, dict) and isinstance(g.get("cases"), list) for g in groups.values()):
            print("error: --groups must hold {name: {\"cases\": [...]}}", file=sys.stderr)
            return 2
        only = (only or set()) | {c for g in groups.values() for c in g["cases"]}
    out = Path(a.out) if a.out else cat / ("packing-pilot.json" if only is not None else "packing.json")
    fs = cat.name
    try:
        if not (cat / "cases.jsonl").is_file():
            raise Fatal(f"no cases.jsonl in {cat}")
        prev = json.loads(out.read_text(encoding="utf-8")) if out.is_file() else {}
        own = [x for x in (a.own_areas.split(",") if a.own_areas is not None else prev.get("own_areas") or []) if x]
        single = [x for x in (a.single.split(",") if a.single is not None else prev.get("single") or []) if x]
        SINGLE.update(single)
        base = json.loads(Path(a.base).read_text(encoding="utf-8")) if a.base else prev.get("base") or []
        if not isinstance(base, list) or not all(isinstance(e, dict) for e in base):
            raise Fatal("--base must hold a JSON list of requires entries")
        size = a.size or prev.get("size") or "auto"
        cases = read_jsonl(cat / "cases.jsonl")
        tool = a.format_tool or prev.get("format_tool") or next(
            (str(e["option"]).split(":")[0] for c in cases for e in (c.get("requires") or []) if isinstance(e, dict) and "option" in e),
            "mkfs")
        invariants = read_jsonl(cat / "invariants.jsonl")
        if only is not None:
            unknown = sorted(only - {r.get("id") for r in cases + invariants})
            if unknown:
                raise Fatal(f"--cases: not in the catalog: {', '.join(unknown)}")
        global PLUGIN_CHECK
        if a.no_plugin is False:
            import gitrel
            PLUGIN_CHECK = getattr(gitrel.load_plugin(fs), "CONFIG_PROBLEM", None)
        fixtures = place(make_items(cases, invariants, set(own), only, groups), base)
    except (Fatal, OSError, json.JSONDecodeError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    names = slugs(fixtures, fs, prev.get("fixtures") or [], tool)
    plan = {"schema": "packing/1", "format": fs, "size": size, "format_tool": tool, "own_areas": own, "single": single, "base": base,
            "fixtures": []}
    left_out = 0
    for f, (key, slug) in zip(fixtures, names):
        cfg = configuration(f["requires"], (groups or {}).get(f.get("group"), {}).get("size") or size, tool)
        variants = {}
        for it in f["items"]:
            # a prose variant is tied to the option value it names; one that names no value of this configuration is left out
            tied = {k: v for k, v in it["prose"].items() if fl.prose_names_config(v, cfg)[0]}
            left_out += len(it["prose"]) - len(tied)
            if it["variant"] or tied:
                variants[it["id"]] = {**it["variant"], **tied}
        plan["fixtures"].append({
            "slug": slug, "key": key, "kind": "shared" if f["why_own"] is None else "own", "why_own": f["why_own"], "era": f["era"],
            "requires": f["requires"], "excludes": f["excludes"], "configuration": cfg,
            "cases": sorted(set(f["ids"])), "variants": variants})
    if UNBUILDABLE:
        plan["unbuildable"] = UNBUILDABLE
    if LEFT_OUT:
        plan["variants_left_out"] = LEFT_OUT
    text = json.dumps(plan, indent=2, ensure_ascii=False) + "\n"
    shared = sum(1 for f in fixtures if f["why_own"] is None)
    line = (f"pack {fs}: {sum(len(f['items']) for f in fixtures)} items in {len(fixtures)} fixtures ({shared} shared, "
            f"{len(fixtures) - shared} own)" + (f", {left_out} untied prose variant(s) left out" if left_out else "")
            + (f", {len(UNBUILDABLE)} unbuildable variant(s) left out" if UNBUILDABLE else ""))
    if a.check:
        stale = not out.is_file() or out.read_text(encoding="utf-8") != text
        print(line + (f"; {out} is stale" if stale else f"; {out} is current"))
        return 1 if stale else 0
    out.write_text(text, encoding="utf-8", newline="\n")
    print(f"{line}; {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
