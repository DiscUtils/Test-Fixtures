"""Compare two JSON observations emitted by the current read-only MirrorInspect."""
import argparse
import json
from pathlib import Path
import re
import sys

GEOMETRY = ("volumeSerial", "diskBytes", "FirstSector", "LastSector", "LogicalSectorSize",
            "PhysicalSectorSize", "SectorSize", "ClusterSize", "recordSize", "indexBlockSize", "ntfsVersion")
DIGESTS = ("rawSha256", "fixedSha256", "normalizedSha256", "usedSha256")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def load(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def validate(obs):
    for key in (*GEOMETRY, "image", "volumeFlags", "journalStatus"):
        require(obs[key] is not None, f"Missing {key}")
    records = obs["records"]
    size = obs["recordSize"]
    require(size > 0 and obs["allocated"] >= obs["logical"] == obs["initialized"]
            == len(records) * size > 0, "Incomplete initialized mirror range")
    for slot, rec in enumerate(records):
        require(rec["slot"] == slot, f"Missing or reordered slot {slot}")
        for side in ("primary", "mirror"):
            entry = rec[side]
            zero = entry["state"] == "zero"
            require(entry["state"] in ("in use", "unused", "zero"), f"Invalid FILE state at {slot}")
            for key in DIGESTS:
                value = entry[key]
                if zero and key != "rawSha256":
                    require(value is None, f"Unexpected zero-slot {key}")
                else:
                    require(isinstance(value, str) and re.fullmatch("[0-9a-f]{64}", value),
                            f"Missing or invalid {key} at {slot}")
            for key in ("sequence", "flags", "lsn", "usa", "baseRef"):
                require((entry[key] is None) == zero, f"Incomplete FILE header at {slot}")
            require(isinstance(entry["attributes"], list), f"Missing attributes at {slot}")
            for a in entry["attributes"]:
                for key in ("type", "name", "id", "flags", "resident", "indexed", "valueSha256"):
                    require(key in a, f"Incomplete attribute at {slot}")
            require(isinstance(entry["names"], list), f"Missing FILE names at {slot}")


def transition(a, b):
    live = "in use"
    if a["state"] != live and b["state"] == live:
        return "allocated"
    if a["state"] == live and b["state"] != live:
        return "released"
    if a["state"] == b["state"] == live and a["sequence"] != b["sequence"]:
        return "reused (sequence changed)"
    if a["state"] != b["state"]:
        return f'{a["state"]} -> {b["state"]}'
    return "no observed transition"


def delta(a, b):
    raw = a["rawSha256"] != b["rawSha256"]
    decoded = a["state"] != "zero" and b["state"] != "zero"
    fixed, norm, used = [a[k] != b[k] if decoded else None for k in DIGESTS[1:]]
    if not raw:
        kind = "unchanged"
    elif not decoded:
        kind = "zero/FILE transition"
    elif not norm:
        kind = "fixup serialization only"
    elif not used:
        kind = "trailing slack (possibly also USA)"
    else:
        kind = "used FILE bytes"
    header = {k: [a[k], b[k]] for k in ("state", "flags", "sequence", "lsn", "baseRef", "usa", "names")
              if a[k] != b[k]}
    def attrs(entry):
        return {(v["type"], v["name"], v["id"]): v for v in entry["attributes"]}
    left, right = attrs(a), attrs(b)
    changes = [dict(before=left.get(k), after=right.get(k)) for k in sorted(left.keys() | right.keys())
               if left.get(k) != right.get(k)]
    return dict(kind=kind, rawChanged=raw, fixedChanged=fixed, normalizedChanged=norm,
                usedChanged=used, header=header, attributeChanges=changes, allocation=transition(a, b))


def compare(before, after):
    validate(before)
    validate(after)
    for k in (*GEOMETRY, "initialized", "logical"):
        require(before[k] == after[k], f"Incompatible {k}: {before[k]} versus {after[k]}")
    rows = []
    for a, b in zip(before["records"], after["records"], strict=True):
        p, m = b["primary"], b["mirror"]
        equal = {k.removesuffix("Sha256"): (p[k] == m[k] if p[k] and m[k] else None) for k in DIGESTS}
        rows.append(dict(slot=b["slot"], primary=delta(a["primary"], p), mirror=delta(a["mirror"], m),
                         finalEqual=equal))
    def identity(o):
        return {k: o[k] for k in ("image", "volumeSerial", "volumeFlags", "journalStatus", "allocated")}
    return dict(before=identity(before), after=identity(after), records=rows)


def table(report):
    print("slot\tprimary change\tmirror change\tfinal raw/fixed/normalized/used equality\tprimary allocation\tmirror allocation")
    for row in report["records"]:
        eq = "/".join("?" if v is None else str(int(v)) for v in row["finalEqual"].values())
        p, m = row["primary"], row["mirror"]
        print(row["slot"], p["kind"], m["kind"], eq, p["allocation"], m["allocation"], sep="\t")
        for label, change in (("primary", p), ("mirror", m)):
            if change["header"] or change["attributeChanges"]:
                attrs = [x["after"] or x["before"] for x in change["attributeChanges"]]
                names = [f'0x{x["type"]:x}/{x["name"]}#{x["id"]}' for x in attrs]
                print(f'  {label} {change["header"]} attributes={names}')


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("before", type=Path)
    parser.add_argument("after", type=Path)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    try:
        report = compare(load(args.before), load(args.after))
        if args.json:
            print(json.dumps(report, indent=2))
        else:
            table(report)
    except (OSError, ValueError, KeyError, TypeError) as e:
        sys.exit(f"Cannot compare observations: {e}")
