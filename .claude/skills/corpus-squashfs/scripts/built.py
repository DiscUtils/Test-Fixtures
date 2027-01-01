#!/usr/bin/env python3
"""What the logs of batches of build-design.sh say, each design between lines `== SLUG`: the lines that are not known to be good, and the count.

  built.py LOG...

A design is clean only when the engine's record of a finished build is there (.corpus-work/squashfs/finished/) and no line speaks against it. A line that
no pattern of GOOD knows is shown: a new message is never passed over."""
import re
import sys
from pathlib import Path

FINISHED = Path(__file__).resolve().parents[4] / ".corpus-work/squashfs/finished"
GOOD = re.compile("|".join((
    r"build-design \S+: finished before", r"new-fixture: \S+: (created \d+ files|reset for a rebuild)", r"build \S+: .* built and logged", r"tally \S+: \d+ cases of",
    r"aimed \S+: ", r"regen-fixture \S+: \d+ file\(s\) written and validated", r"elsewhere \S+: ", r"replay \S+: \d+ steps replayed; the rebuild tallies the same",
    r"lint-fixture: .* 0 problem\(s\)", r"lint-fixture: .* \[fill-left\]$", r".*\[fill-left\]", r"image: ", r"batch: ", r"store-pack ", r"\s*dmesg\(1\) may have more", r"\s*$",
    r"(real|user|sys)\s")))


def summary(text, finished):
    """({design: [line]} of those that are not clean, designs, the one at work). `finished`: whether a design has the engine's record"""
    bad, slugs, now = {}, [], None
    for line in text.split("\n"):
        if line.startswith("== "):
            now = line[3:].strip()
            slugs.append(now)
        elif now and not GOOD.match(line):
            bad.setdefault(now, []).append(line.strip())
    for s in slugs:
        if s not in bad and not finished(s):
            bad[s] = ["no record of a finished build"]
    return bad, slugs, now


def main(logs):
    sys.stdout.reconfigure(errors="backslashreplace")
    total = clean = 0
    for log in logs:
        bad, slugs, now = summary(Path(log).read_text(encoding="utf-8", errors="backslashreplace"), lambda s: (FINISHED / f"{s}.json").is_file())
        if "batch: " not in Path(log).read_text(encoding="utf-8", errors="replace")[-200:]:   # the last one is at work
            slugs, bad = [s for s in slugs if s != now], {s: x for s, x in bad.items() if s != now}
        for s, lines in bad.items():
            for x in lines[:4]:
                print(f"{s.removeprefix('squashfs-')} | {x[:260]}")
        total, clean = total + len(set(slugs)), clean + len(set(slugs) - set(bad))
    print(f"{total} built, {clean} clean")


if __name__ == "__main__":
    main(sys.argv[1:])
