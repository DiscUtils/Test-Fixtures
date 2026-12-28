#!/usr/bin/env python3
"""Writes the LVM2 fixture plan from the catalog: catalog/lvm/fixture-plan.tsv (case, fixture, route) and fixture-plan.md. Run it again
after the catalog changes. A case that a design of catalog/lvm/designs tags stays there; every other live case is placed by the rules
below, by its area, scope and route, and by its tags in etc/plan-tags.tsv:
    group N        a group of its own on N disks
    fixture NAME   not in a fixture with cases of another NAME (lvm-<area>-NAME)
    writer VER     written by this installed lvm2: the record's era names another release of the same range
    skip           left out; the row says why
    home SLUG      of several designs that tag it, the one that is its fixture here (default: the first by name)
A tag row holds the start of the case's scenario; a row whose case is gone or says something else now stops the plan.
Usage: python plan.py [--catalog DIR] [--dry]    --catalog: the folder with cases.jsonl (default catalog/lvm here; the designs and the
written plan are always here); --dry writes nothing. Prints one line. Exit 1 when a case has no place or a tag is stale."""
import argparse
import collections
import json
import re
import sys
from pathlib import Path

REPO = next(p for p in Path(__file__).resolve().parents if (p / "tools" / "corpus").is_dir())
CAT = REPO / "catalog" / "lvm"

# what no image of ours can hold or show. The key is a phrase of the scenario, so a renumbering does not break it.
SKIP = [
    (r"s390 DASD", "the DASD format is a property of the device, not of the image"),
    (r"pmem mode", "needs persistent memory; the disk form is the same as in SSD mode"),
    (r"Table option start_sector|type name persistent is likewise|Table chunk size 0|merge failed|status values lvm2 reports|"
     r"thread_count_config values", "a table option or a state of the running kernel; nothing on the disk differs"),
    (r"raid4/5/6 write-journal|r5l\) meta block|raid5 journal payloads|journal device left unclean|md PPL",
     "an md form that lvm2 text cannot name"),
    (r"HMAC \(sb_mac\)|journal_crypt|JOURNAL_MAC_PER_SECTOR", "a keyed dm-integrity form that lvm2 text cannot name"),
]
TAGS = Path(__file__).resolve().parent / "etc" / "plan-tags.tsv"
LV_PER_IMAGE = 24     # LVs of a few MiB in one group; a rest of up to 3 more goes with them
VDO_PER_IMAGE = 5     # VDO volumes in one image: each takes some hundred MiB of the VM's memory
DISKS = 9             # PVs with a group of their own: $IMG and $IMG1..$IMG8; a rest of up to 3 more goes with them
SCOPE = {"LABEL": "disk", "PVHDR": "disk", "PV": "disk", "MDA": "disk", "VG": "group", "TEXT": "group"}
AREAS = {"headers": "PV labels, headers and metadata areas", "text": "text metadata", "seg": "segments", "mirror": "mirrors",
         "snap": "old snapshots", "raid": "RAID", "thin": "thin pools and volumes", "cache": "cache pools and cachevols",
         "writecache": "writecache", "integrity": "integrity", "vdo": "VDO",
         "layers": "segments, mirrors, old snapshots, RAID, writecache and integrity",
         "sparse": "thin pools, caches and VDO"}
SETTINGS = {
    "disk": "one small PV per case, each in a group of its own named after the case, or an orphan",
    "group": "small PVs for each case, each with a group of its own named after the case",
    "lv": "one group on five PVs, extents of 1 MiB; an LV or a small stack per case, named after it",
    "vdo": "one group on one sparse 64 GiB PV, 5 GiB pools with 128 MiB slabs and the smallest index; one pool per case that changes "
           "the volume, shared by the cases that only read it"}


def routes(case):
    b = case["build"] if isinstance(case["build"], list) else [case["build"]]
    kinds = []
    for x in b:
        if x["by"] == "field-edit":
            kinds.append(("edit", ""))
        elif str(x.get("era", "latest")).startswith("older:"):
            kinds.append(("older", x["era"][6:]))
        else:
            kinds.append(("latest", ""))
    return kinds


KINDS = {"damaged": "that are refused, or read with kernel warnings; no sound volume beside them", "large": "that need large sparse disks",
         "flagged": "with a flag that a check clears before the kernel looks, and others that read as sound",
         "unsettled": "made by editing fields, how they read not seen yet; split after the first run"}


def version(era):
    """'lvm2 v2_02_171' -> 'lvm2-2-02-171'; a tool named inside a package keeps the package."""
    m = re.search(r"([a-z][a-z0-9-]*) v?([0-9][0-9_.]*)$", era)
    return f"{m[1].replace('thin-provisioning-tools', 'tpt')}-{re.sub('[_.]', '-', m[2])}" if m else "other"


def tags(cases):
    """({case: (group disks or None, fixture name or None)}, {case: why it is left out}, problems, {case: lvm2 version}, {case: its design})."""
    by, out, skip, bad, writer, home = {r["id"]: r for r in cases}, {}, {}, [], {}, {}
    for line in TAGS.read_text(encoding="utf-8").splitlines()[1:]:
        case, tag, value, start, why = line.split("\t")
        if case not in by or not by[case]["scenario"].startswith(start):
            bad.append(f"{case} ({start!r})")
        elif tag == "skip":
            skip[case] = why
        elif tag == "writer":
            writer[case] = value
        elif tag == "home":
            home[case] = value
        else:
            group, fixture = out.get(case, (None, None))
            out[case] = (int(value), fixture) if tag == "group" else (group, value)
    return out, skip, bad, writer, home


def chunks_of(rows, size, weight, rest):
    """Consecutive groups of rows of at most `size` weight; a last one of at most `rest` weight joins the one before."""
    out, room = [], 0
    for r in rows:
        w = weight(r)
        if not out or w > room and w:
            out.append([])
            room = size
        out[-1].append(r)
        room -= w
    if len(out) > 1 and sum(map(weight, out[-1])) <= rest:
        out[-2:] = [out[-2] + out[-1]]
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--catalog", type=Path, default=CAT)
    ap.add_argument("--dry", action="store_true")
    a = ap.parse_args()
    cases = [r for r in map(json.loads, (a.catalog / "cases.jsonl").read_text(encoding="utf-8").splitlines()) if r["status"] != "retired"]
    tagged, left, stale, writer, home = tags(cases)
    shown = set()     # what an unchanged VDO volume shows needs no volume of its own
    tally = REPO / "images" / "lvm" / "lvm-vdo-base.tally.json"
    if tally.is_file():
        shown = {c for c, x in json.loads(tally.read_text(encoding="utf-8"))["cases"].items() if x.get("count")}
    placed, how = {}, {}
    fixtures = collections.OrderedDict()
    for p in sorted((CAT / "designs").glob("*.json")):
        d = json.loads(p.read_text(encoding="utf-8"))
        ids = {c for s in d["steps"] for c in s.get("case", [])}
        fixtures[d["slug"]] = {"purpose": d["purpose"], "settings": f"designed: {1 + len(d['configuration'].get('devices', []))} disk(s) of "
                               f"{d['configuration']['size']}", "scope": "design"}
        for c in ids:
            if home.get(c, d["slug"]) == d["slug"]:
                placed.setdefault(c, d["slug"])
            how[c] = "design"
    designed = set(fixtures)
    buckets = collections.defaultdict(list)
    skipped = {}
    for r in cases:
        i = r["id"]
        if i in placed:
            continue
        why = left.get(i) or next((w for pat, w in SKIP if re.search(pat, r["scenario"])), None)
        if why:
            skipped[i] = why
            continue
        kinds = dict(reversed(routes(r)))    # the first route of a kind
        text = json.dumps(r["build"])
        feature = i.split("-")[1]
        scope = SCOPE.get(feature, "vdo" if r["area"] == "vdo" else "lv")
        word = str(r["expected"].get("reader", "") if isinstance(r["expected"], dict) else [e.get("reader") for e in r["expected"]])
        route = "latest" if "latest" in kinds else "edit" if "edit" in kinds else "older"
        # an edit of the text that the reader may refuse takes its whole group with it: a group of its own
        if scope == "lv" and route == "edit" and "lvm2_text_metadata" in text and "reads-as-valid" not in word:
            scope = "group"
        group, name = tagged.get(i, (None, ""))
        if group and scope in ("lv", "vdo"):
            scope = "group"
        if scope in ("lv", "vdo") and not name and word in ("refuses", "warn-continue", "read-only-only"):
            name = "damaged"   # its kernel lines and its repair stay away from the sound volumes
        if scope in ("lv", "vdo") and not name and route == "edit" and word == "unobserved":
            name = "unsettled"   # nobody has seen how it reads: apart from both until its first run says which it is
        how[i] = route
        if route == "older":
            buckets[(r["area"], scope, "older", version(f"lvm2 v{writer[i]}" if i in writer else kinds["older"]))].append(r)
        else:
            area = "headers" if scope == "disk" and r["area"] in ("label", "mda") else r["area"]
            if area in ("seg", "mirror", "snap", "raid", "writecache", "integrity") and (scope == "group" or name in ("damaged", "unsettled")):
                area = "layers"   # few of each kind: together
                name = name or ("damaged" if word in ("refuses", "warn-continue", "read-only-only") else "unsettled" if route == "edit" and word == "unobserved" else "")
            elif name == "large" or route == "edit" and not name and area in ("mirror", "snap", "writecache"):
                area, scope = "sparse" if name else "layers", "lv"   # a few cases each
            buckets[(area, scope, "" if name else route, name or "")].append(r)
    old = collections.defaultdict(list)
    for (area, scope, route, ver), rows in sorted(buckets.items()):
        if route == "older":
            old[ver] += [r["id"] for r in rows]     # one image per old release: its writers are not mixed
            continue
        kind = ver or {"latest": "written", "edit": "edited"}[route]
        part = "" if area == "headers" else {"group": "group-", "disk": "pv-"}.get(scope, "")
        if scope == "lv":
            chunks = chunks_of(rows, LV_PER_IMAGE, lambda r: 1, 3)
        elif scope == "vdo":   # first the cases an unchanged volume shows, which share one
            rows = sorted(rows, key=lambda r: r["id"] not in shown)
            chunks = chunks_of(rows, VDO_PER_IMAGE, lambda r: int(r["id"] not in shown), 0)
        else:
            chunks = chunks_of(rows, DISKS, lambda r: tagged.get(r["id"], (1, ""))[0] or 1, 3)
        for n, chunk in enumerate(chunks):
            slug = f"lvm-{area}-{part}{kind}" + (f"-{n + 1}" if len(chunks) > 1 else "")
            if slug in designed:
                slug += "-more"     # what the design of that name does not make
            if slug in fixtures:
                sys.exit(f"plan: two groups of cases want the name {slug}")
            fixtures[slug] = {"purpose": f"{AREAS[area]}: forms " + {"latest": "the current writers make", "edit": "made by editing fields"}.get(
                                  route, KINDS.get(ver, "")),
                              "settings": SETTINGS[scope] + (", on sparse disks as large as the form needs" if ver == "large" else ""), "scope": scope}
            for r in chunk:
                placed[r["id"]] = slug
    for ver, ids in sorted(old.items()):
        slug = f"lvm-old-{ver}"
        fixtures[slug] = {"purpose": f"Past forms written by {ver}", "settings": "a group per case where the release allows it; the kernel the release needs",
                          "scope": "older"}
        for i in ids:
            placed[i] = slug
    lost = [r["id"] for r in cases if r["id"] not in placed and r["id"] not in skipped]
    members = collections.defaultdict(list)
    for r in cases:
        if r["id"] in placed:
            members[placed[r["id"]]].append(r["id"])
    rows = ["case\tfixture\troute"] + [f"{r['id']}\t{placed.get(r['id'], '-')}\t{how.get(r['id'], skipped.get(r['id'], ''))}" for r in cases]
    if not a.dry:
        (CAT / "fixture-plan.tsv").write_text("\n".join(rows) + "\n", encoding="utf-8", newline="\n")
    ranges = lambda ids: ", ".join(x[4:] for x in ids)
    n = len(placed.keys() & {r["id"] for r in cases})
    out = ["# LVM2 fixture plan (draft)", "", "Generated by `.claude/skills/corpus-lvm/scripts/plan.py` from the catalog and the designs; do not edit by hand. "
           "`fixture-plan.tsv` has one row per case.", "",
           f"{len(fixtures)} fixtures hold {n} of {len(cases)} live cases; {len(skipped)} are left out. Each holds far less than 1 GiB of data: "
           "large disks are sparse.", "",
           "- `written`: made by the current lvm2, the thin and vdo tools or the kernel. `edited`: made with `$LVMEDIT`. A case with both routes "
           "takes the writer's.",
           "- A case whose form can stop a group from reading has a group of its own (`group`). A refused volume, or one with kernel warnings, is "
           "in a `damaged` fixture that holds no sound volume whose silence matters: most kernel lines name no volume. A target edit that "
           "nobody has seen read is in an `unsettled` fixture; after its first run a tag of `etc/plan-tags.tsv` moves it. In `damaged` fixtures each case is read in a boot that starts its own volumes only, and its checker "
           "word is that of its own pool, group or disk. The tags and their reasons: `.claude/skills/corpus-lvm/scripts/etc/plan-tags.tsv`.",
           "- No case needs Windows, macOS, DOS or NetBSD as the writer.", "", "## Fixtures", "",
           "| Fixture | Cases | Purpose | Settings |", "|---|---|---|---|"]
    out += [f"| `{s}` | {len(members[s])} | {f['purpose']} | {f['settings']} |" for s, f in fixtures.items()]
    out += ["", "## Cases per fixture", ""] + [f"- `{s}`: {ranges(members[s])}" for s in fixtures]
    out += ["", "## Left out", "", "| Reason | Cases |", "|---|---|"]
    by = collections.defaultdict(list)
    for i, w in skipped.items():
        by[w].append(i)
    out += [f"| {w} | {ranges(ids)} |" for w, ids in by.items()]
    if not a.dry:
        (CAT / "fixture-plan.md").write_text("\n".join(out) + "\n", encoding="utf-8", newline="\n")
    print(f"plan: {len(fixtures)} fixtures, {n} cases placed, {len(skipped)} left out, {len(lost)} without a place {lost[:5]}"
          + (f", {len(stale)} stale tag(s): {'; '.join(stale)}" if stale else ""))
    return 1 if lost or stale else 0


if __name__ == "__main__":
    sys.exit(main())
