#!/usr/bin/env python3
"""Writes catalog/reiser3/designs/<slug>.json from the tables (disks.py, broken.py, closed.py), one per image.

    make-designs.py [--check] [SLUG...]    all, or these; --check: exit 1 when a file differs, and name the cases of the catalog that no image has
    make-designs.py --readers              each image and the kernel of its view
    make-designs.py --readme SLUG...       the purpose in a readme that has none yet
    make-designs.py --registry             section 8 of rules.md
Run from the repository root; Python 3.9+."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import designlib as dl  # noqa: E402
import disks  # noqa: E402,F401
for more in ("broken", "closed"):
    if (Path(__file__).resolve().parent / f"{more}.py").is_file():
        __import__(more)


def main():
    if sys.argv[1:] == ["--readers"]:
        for slug, im in dl.IMAGES.items():
            print(slug.removeprefix("reiser3-"), im.reader)
        return 0
    if sys.argv[1:2] == ["--readme"]:
        for slug in sys.argv[2:]:
            p = dl.CATALOG.parents[1] / "images" / "reiser3" / f"reiser3-{slug}.readme.md"
            im, text = dl.IMAGES["reiser3-" + slug], p.read_text(encoding="utf-8")
            more = dl.RECORDS[next(iter(im.cases))]["mistake"] if len(im.cases) < 3 else "Each case has its files in the folder of its name, or is a state of the whole volume."
            p.write_text(text.split("<fill")[0].rstrip("\n") + f"\n\n{im.purpose} {more}\n" if "<fill" in text else text, encoding="utf-8", newline="\n")
        return 0
    if sys.argv[1:] == ["--registry"]:
        sys.path.insert(0, str(dl.CATALOG.parents[1] / "tools" / "corpus" / "phase2"))
        import phase2
        p = dl.CATALOG / "rules.md"
        rows = ["| Key | Meaning | Kind | Encoding | Source |", "|---|---|---|---|---|", *(f"| `{k}` | {' | '.join(v)} |" for k, v in phase2.REGISTRY.items())]
        p.write_text(p.read_text(encoding="utf-8").split("## 8. Scoped view keys")[0] + "## 8. Scoped view keys\n\nWritten by `make-designs.py --registry` from `REGISTRY` in the plug-in's phase2.py; "
                     "do not edit by hand. The disk's own values are the tally's facts (`facts.md`).\n\n" + "\n".join(rows) + "\n", encoding="utf-8", newline="\n")
        return 0
    a = [x for x in sys.argv[1:] if x != "--check"]
    check, bad = "--check" in sys.argv, 0
    out = dl.CATALOG / "designs"
    out.mkdir(exist_ok=True)
    for slug, im in dl.IMAGES.items():
        if a and slug not in a and slug.removeprefix("reiser3-") not in a:
            continue
        text = json.dumps(im.design(), indent=1, ensure_ascii=True) + "\n"
        p = out / f"{slug}.json"
        if p.is_file() and p.read_text(encoding="utf-8") == text:
            continue
        bad += 1
        print(slug)
        if not check:
            p.write_text(text, encoding="utf-8", newline="\n")
    if not a:
        for p in out.glob("*.json"):
            if p.stem not in dl.IMAGES:
                print(f"no table has {p.name}")
                bad += 1
        have = {c for im in dl.IMAGES.values() for c in im.cases}
        left = sorted(set(dl.RECORDS) - have)
        print(f"{len(dl.IMAGES)} images, {len(have)} cases; without one: {len(left)}: {' '.join(x[8:] for x in left)}")
    return int(check and bad > 0)


if __name__ == "__main__":
    sys.exit(main())
