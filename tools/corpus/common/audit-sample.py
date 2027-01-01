#!/usr/bin/env python3
"""The closing sample of a format (corpus-discover 8): draw finished cases for a judge, then turn the verdicts into error rates.

Usage, from the repository root:
    python tools/corpus/common/audit-sample.py --fs <fs> [--size 30] [--seed 1] [--images images/<fs>] [--out DIR]
    python tools/corpus/common/audit-sample.py --fs <fs> --rates [--out DIR]

A case is finished when a fixture's manifest has it in `expect.cases`. The sample is random, by --seed, with at least one case of every
class that has finished ones; a second sample takes another seed. Written to DIR (default .corpus-work/<fs>/sample/<seed>), a line per case:
  sample.jsonl    `n`, `id`, `image` (the file that a reader opens), `record` without what tells its class or answer; `id` has no class word
                  (`FAT-CHAIN-042`), since numbers are used once per area
  answers.jsonl   `n`, `id` (the case's name), `record` with the fields taken out (`class`, `cause`, `guard`, `check`, `expected`), and
                  `expect`: the case's entry of the manifest, with the manifest's `open`
--rates reads DIR/verdicts.jsonl (a line per line of the sample, in order: `n`, `id`, `kind`, `verdict` correct|error|cannot-tell, `severity`
major|minor|null, `what`, `evidence`; corpus-unit, kinds/gaps.md, part sample) and prints the counts, then all errors and the major ones
as a share of the cases that could be judged, with a 95% interval (Wilson), then the errors per class. Exit 1 when the verdicts do not
fit the sample, or a finished case is not in the catalog; 2 when there is nothing to draw. Python 3.9+, stdlib only.
"""
import argparse
import collections
import json
import math
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import casebook  # noqa: E402

HIDDEN = ("class", "cause", "guard", "check", "expected")


def finished(images):
    """{case: [(image file, entry of `expect.cases`, `open`)]} over the manifests of a folder"""
    out = collections.defaultdict(list)
    for p in sorted(Path(images).glob("*.manifest.json")):
        m = json.loads(p.read_text(encoding="utf-8"))
        image = next(i["file"] for i in m["images"] if i["role"] == "image")
        for e in (m.get("expect") or {}).get("cases") or []:
            out[e["id"]].append((image, e, m["expect"].get("open")))
    return out


def draw(ids, size, rng):
    """a random sample with every class that `ids` has, in the order of the names"""
    by = collections.defaultdict(list)
    for i in sorted(ids):
        by[casebook.class_of(i)].append(i)
    first = [rng.choice(by[c]) for c in casebook.CLASSES if by[c]]
    rest = sorted(set(ids) - set(first))
    return sorted(first + rng.sample(rest, min(len(rest), max(0, size - len(first)))))


def sample(a, folder):
    cases, held = casebook.cases(Path("catalog") / a.fs), finished(a.images or f"images/{a.fs}")
    if lost := sorted(i for i in held if i not in cases):
        print(f"audit-sample: {len(lost)} finished case(s) are not in cases.jsonl: {', '.join(lost[:5])}", file=sys.stderr)
        return 1
    if not held:
        print("audit-sample: no manifest has a case in `expect`", file=sys.stderr)
        return 2
    rng = random.Random(a.seed)
    picked = draw(held, a.size, rng)
    rng.shuffle(picked)                                   # in the order of names the classes would stand together
    asked, answers = [], []
    for n, i in enumerate(picked, 1):
        image, entry, opens = rng.choice(held[i])
        target, _, area, number = casebook.parse(i)
        blind = f"{target}-{area}-{number:03d}"
        asked.append({"n": n, "id": blind, "image": image, "record": {k: blind if k == "id" else v for k, v in cases[i].items() if k not in HIDDEN}})
        answers.append({"n": n, "id": i, "record": {k: cases[i][k] for k in HIDDEN if k in cases[i]}, "expect": {"open": opens, **entry}})
    folder.mkdir(parents=True, exist_ok=True)
    for name, rows in (("sample.jsonl", asked), ("answers.jsonl", answers)):
        (folder / name).write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8", newline="\n")
    by = collections.Counter(map(casebook.class_of, picked))
    print(f"{len(picked)} of {len(held)} finished case(s), {', '.join(f'{c} {by[c]}' for c in casebook.CLASSES if by[c])}, seed {a.seed}: {folder}")
    return 0


def interval(k, n):
    """the 95% interval of k in n (Wilson), which also holds for none and for few"""
    z, p = 1.96, k / n
    mid, half = (p + z * z / (2 * n)) / (1 + z * z / n), z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return max(0, mid - half), min(1, mid + half)


def rates(folder):
    answers, verdicts = casebook.read_lines(folder / "answers.jsonl"), casebook.read_lines(folder / "verdicts.jsonl")
    bad = [] if [v.get("n") for v in verdicts] == [x["n"] for x in answers] else ["they are not one per line of the sample, in its order"]
    bad += [f"n {v.get('n')}: verdict {v.get('verdict')!r}, severity {v.get('severity')!r}" for v in verdicts
            if v.get("verdict") not in ("correct", "error", "cannot-tell") or (v["verdict"] == "error") != (v.get("severity") in ("major", "minor"))]
    if bad:
        print(f"audit-sample: verdicts.jsonl: {'; '.join(bad[:5])}", file=sys.stderr)
        return 1
    errors = [(casebook.class_of(x["id"]), v) for x, v in zip(answers, verdicts) if v["verdict"] == "error"]
    major, unsure = sum(v["severity"] == "major" for _, v in errors), sum(v["verdict"] == "cannot-tell" for v in verdicts)
    judged = len(verdicts) - unsure
    print(f"{len(verdicts)} case(s): {judged - len(errors)} correct, {major} major, {len(errors) - major} minor, {unsure} cannot tell")
    for label, k in (("all errors", len(errors)), ("major errors", major)) if judged else ():
        low, high = interval(k, judged)
        print(f"{label}: {k / judged:.0%} (95% interval {low:.0%} to {high:.0%})")
    of = collections.Counter(casebook.class_of(x["id"]) for x in answers)
    for c in casebook.CLASSES:
        if n := sum(k == c for k, _ in errors):
            print(f"  {c}: {n} of {of[c]} wrong, {sum(k == c and v['severity'] == 'major' for k, v in errors)} major")
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--fs", required=True)
    ap.add_argument("--size", type=int, default=30)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--images")
    ap.add_argument("--out")
    ap.add_argument("--rates", action="store_true")
    a = ap.parse_args()
    folder = Path(a.out or f".corpus-work/{a.fs}/sample/{a.seed}")
    try:
        return rates(folder) if a.rates else sample(a, folder)
    except (OSError, ValueError, KeyError, StopIteration) as e:
        print(f"audit-sample: {type(e).__name__}: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
