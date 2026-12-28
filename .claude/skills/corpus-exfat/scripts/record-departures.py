#!/usr/bin/env python3
"""Holds the built images against their records: what a record's route puts on the disk and the image does not have.

    record-departures.py [--all] [SLUG or pattern ...]

For a case (or break) with an edit route: every edit's bytes must lie, in the stored image, at the place that its words name. The place is found on the
trial's base image (make-designs.py try), which has the layout the record counts with and not the edit. For a writer's route: every option of the record's
command is in the format command. A route of the driver's own calls has neither: it is counted as not held here, and its form is what the case rule and the design's
forms ask (make-designs.py try). A case agrees when one of its routes is wholly there. What departs is held against catalog/exfat/departures.tsv (record, image,
why): a line there settles it, `*` as the image: in all. --all prints the settled ones too. In WSL as root, from the repository root. Exit 1 when one is not settled.
Python 3.10+, standard library only."""
import fnmatch
import importlib.util
import json
import re
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
sys.path[:0] = [str(HERE), str(REPO / "tools" / "corpus" / "common")]
import cases_edited  # noqa: E402
import fixturelib as fl  # noqa: E402
import records  # noqa: E402
from exfatedit import Editor, Wrong, value  # noqa: E402

spec = importlib.util.spec_from_file_location("make_designs", HERE / "make-designs.py")
md = importlib.util.module_from_spec(spec)
spec.loader.exec_module(md)
TAIL = "-img0.vhdx"


def options(argv):
    """{option: value} of a format command; a value of the record in another writing (4K, 0x) is a number."""
    out, k = {}, None
    for a in argv:
        if isinstance(a, dict):
            a = bytes.fromhex(a["bytes_hex"]).decode("utf-8", "replace")
        if re.match(r"--?\w", a):
            k, _, v = a.partition("=")
            out[k] = v
        elif k and not out[k]:
            out[k] = a
    return out


def number(v):
    m = re.fullmatch(r"(0x[0-9a-fA-F]+|\d+)([KMG]?)", v)
    return int(m[1], 0) << {"": 0, "K": 10, "M": 20, "G": 30}[m[2]] if m else v


def lacks(route, design, editor, img, folder=None):
    out = []
    if route.get("edits"):
        if editor is None:
            return ["no trial base: run make-designs.py try"]
        if folder:                                             # the case has a folder of its own: the record's paths lie below it
            route = {"edits": [{**e, "structure": cases_edited.moved(folder, [e["structure"]])[0]} for e in route["edits"]]}
        todo = [(e, None) for e in route["edits"]]
        for e, _ in todo:
            what = f"{e['structure']}: {e['field']}@{e['offset']}"
            try:
                want = value(str(e["value"]))
                runs = editor.part(editor.runs(e["structure"]), e["offset"])
            except (Wrong, IndexError) as x:
                out.append(f"{what}: {x}")
                continue
            got = b""
            with open(img, "rb") as f:
                for o, n in runs:
                    f.seek(o)
                    got += f.read(min(n, len(want) - len(got)))
            later = [x for x in route["edits"] if x is not e and x["structure"] == e["structure"] and e["offset"] <= x["offset"] < e["offset"] + len(want)]
            if got != want and not later:
                out.append(f"{what}: {got[:12].hex()} for {want[:12].hex()}")
        return out
    fmt, have = design["configuration"]["format"], options(design["configuration"]["format"][1:])
    if (route.get("writer") or fmt[0]) in ("mkfs.exfat", "mkexfatfs") and (route.get("writer") or fmt[0]) != fmt[0]:
        return [f"made by {fmt[0]}, not {route['writer']}"]
    if not route.get("options"):
        return None
    for k, v in options(route["options"]).items():
        if k not in have or k != "--upcase" and number(have[k]) != number(v):
            out.append(f"option {k} {v}: {have.get(k)}")
    return out


def base_of(design):
    p = md.base_path(design)
    return Editor(str(p)) if p.is_file() else None


def main():
    a = sys.argv[1:]
    everything = "--all" in a
    want = [x for x in a if x != "--all"]
    recs, bad, n, silent = records.load(), 0, 0, 0
    settled = {(r["record"], r["image"]): r["why"] for r in md.rows(md.CATALOG / "departures.tsv")}
    with tempfile.TemporaryDirectory(prefix="departures-") as work:
        for p in fl.kept_files(fl.image_dir("exfat"), "*" + TAIL):
            slug = p.name[:-len(TAIL)]
            if want and not any(fnmatch.fnmatch(slug, w) for w in want):
                continue
            design = json.loads((md.CATALOG / "designs" / f"{slug}.json").read_text(encoding="utf-8"))
            raw, editor = fl.unpack_image(p, Path(work) / "raw"), base_of(design)
            for c in design["shows"]:
                routes = records.routes(recs[c])
                if m := re.search(r"-b(\d+)$", slug):
                    routes = [routes[int(m[1])]]
                said = [x for x in (lacks(r, design, editor, raw, c.replace("EXFAT-", "", 1) if ["mkdir", f"$MOUNT/cases/{c}"] in [s["argv"] for s in design["steps"]] else None) for r in routes) if x is not None]
                if [] not in said and len(said) < len(routes):
                    silent += 1
                    if everything:
                        print(f"{slug}: {c}: the driver's calls, not held here")
                    continue
                n += 1
                said = min(said, key=len)
                why = settled.get((c, slug)) or settled.get((c, "*"))
                if said and (everything or not why):
                    print(f"{slug}: {c}: {'; '.join(said)[:300]}" + (f" [settled: {why}]" if why else ""))
                bad += bool(said and not why)
            raw.unlink()
    print(f"{n} case(s) held against their records, {bad} depart without a reason; {silent} by the driver's own calls, held by their case rule only")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
