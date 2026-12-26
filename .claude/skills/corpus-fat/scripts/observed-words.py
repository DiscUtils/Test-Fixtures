#!/usr/bin/env python3
"""The words of fsck.fat's repair that the catalog states otherwise, from the observations of the final images: a table (Markdown) of record, image, the
word observed, the catalog's, and the reason in checker-words.tsv. Below it, what checker-words.tsv names and no final image shows yet.

    observed-words.py            from .corpus-work/fat/observe/*.observation.json of this worktree
Then the images on which a label tool shows another label, held against the plan's label-differs.tsv, and linux-choice.tsv.
Exit 1 when an observed word differs and checker-words.tsv has no line for it, or a label tool's answer is not the plan's. Python 3.9+, standard library only."""
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]


def main():
    known = {}
    for name in ("cases", "invariants"):
        for line in (ROOT / "catalog/fat" / f"{name}.jsonl").read_text(encoding="utf-8").splitlines():
            r = json.loads(line)
            known[r["id"]] = r["expected"].get("checker")
    told = {w: (word, why) for w, word, why in (x.split("\t") for x in (HERE / "checker-words.tsv").read_text(encoding="utf-8").splitlines()[2:])}
    rows, seen, bad, n = [], set(), 0, 0
    sys.path.insert(0, str(ROOT / "tools/corpus/phase2"))
    import finished
    stale = []
    for p in sorted((ROOT / ".corpus-work/fat/observe").glob("*.observation.json")):
        slug = p.name[:-len(".observation.json")]
        if finished.why_not(slug):                                 # another design or view since: its words say nothing
            stale.append(slug)
            continue
        for cid, x in json.loads(p.read_text(encoding="utf-8"))["cases"].items():
            want, got = known.get(cid), x.get("checker")
            if isinstance(want, list):
                k = int(re.search(r"-b(\d+)$", slug)[1])
                want = [e["action"] for e in want if e.get("element", k) == k]
            want = [want] if isinstance(want, str) else want or []
            if got in (None, "unobserved") or not want:
                continue
            n += 1
            if got in want or got == "no-change" and "not-detected" in want or got == "crashes" and "abort" in want:
                continue
            who = next((w for w in (slug, cid) if told.get(w, ("",))[0] == got), None)
            seen.add(who)
            bad += who is None
            rows.append(f"| {cid} | {slug} | {got} | {'/'.join(want)} | {told[who][1] if who else '**no reason given**'} |")
    print(f"{n} checker words observed on final images, {len(rows)} differ from the catalog, {bad} without a reason.\n\n| Record | Final image | Observed | Catalog | Why |\n|---|---|---|---|---|")
    print("\n".join(sorted(rows)))
    print(f"\nLeft out, not finished since their last change: {len(stale)}" + (f" ({', '.join(stale[:12])}{' ...' if len(stale) > 12 else ''})" if stale else ""))
    print("\nNo final image yet: " + (", ".join(sorted(set(told) - seen)) or "none"))
    # the label tools: the plan's answers (label-differs.tsv, from the trial) against those of the final images' views
    keys, wrong = ("fatlabel", "mlabel", "blkid"), 0
    plan = {x[0]: x[1:] for x in (y.split("\t") for y in (ROOT / "catalog/fat/label-differs.tsv").read_text(encoding="utf-8").splitlines()[1:])}
    print("\n## Labels: one tool shows another one (add as an alternative, not as a mistake)\n\n| Image | Records | Right | fatlabel | mlabel | blkid | Final image |\n|---|---|---|---|---|---|---|")
    for p in sorted((ROOT / "images/fat").glob("*.view.jsonl")):
        slug = p.name[:-len(".view.jsonl")]
        for line in p.read_text(encoding="utf-8").splitlines():
            v = json.loads(line).get("volume") or {}
            if "fat:label_fatlabel" in v:
                said = ["failed" if k in v["fat:label_failed"] else v[f"fat:label_{k}"] or "none" for k in keys]
                if "failed" not in said and len(set(said)) > 1 and (slug not in plan or plan[slug][1:] != said):
                    plan[slug], wrong = plan.get(slug, ["?"] * 4) + ["differs: " + ", ".join(said)], wrong + 1
                elif slug in plan:
                    plan[slug] = plan[slug] + ["same"]
    for slug, x in sorted(plan.items()):
        d = json.loads((ROOT / "catalog/fat/designs" / f"{slug}.json").read_text(encoding="utf-8"))
        print(f"| {slug} | {', '.join(d.get('shows', {}))} | {' | '.join(x if len(x) > 4 else x + ['not built'])} |")
    rows = [x.split("\t") for x in (HERE / "linux-choice.tsv").read_text(encoding="utf-8").splitlines()[2:]]
    print(f"\n## Linux's choice: {len(rows)} records whose own notes name a reader or the specification that does otherwise (state the other answer as an alternative)\n\n| Record | The other reading |\n|---|---|")
    print("\n".join(f"| FAT-{a} | {b} |" for a, b in rows))
    refuse = sorted({x[0] for x in (y.split("\t") for y in (ROOT / "catalog/fat/fixture-plan.tsv").read_text(encoding="utf-8").splitlines()[1:]) if x[7].startswith("a reader may refuse")})
    print(f"\n## Breaks that Linux reads and another reader may refuse: {len(refuse)} (allow an error as an alternative)\n\n" + ", ".join(refuse))
    return bad > 0 or wrong > 0


if __name__ == "__main__":
    sys.exit(main())
