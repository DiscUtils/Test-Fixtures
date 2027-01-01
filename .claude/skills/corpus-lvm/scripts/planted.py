#!/usr/bin/env python3
"""What the edits of a broken form write over, sector by sector against its base: does a planted decoy replace sound data (SI-117)?

    planted.py [NAME...] > TABLE     NAME: a case of etc/breaks.txt; none: every one. In WSL as root; the bases are probe-breaks.py's

One row per break, sectors of 512 bytes: `free` held zeros; `shown` held content that the right reader shows on the sound base; `hidden` held
content that no volume shows; `text` held text of a metadata area; `field` held metadata of which at most 48 bytes change; `whole` held
metadata of which more change: a planted block over live metadata has these, and so has a block that is itself what the rule is about."""
import os
import shutil
import sys
from importlib import util
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = util.spec_from_file_location("probe_breaks", HERE / "probe-breaks.py")
pb = util.module_from_spec(spec)
spec.loader.exec_module(pb)
KINDS = ("free", "shown", "hidden", "text", "field", "whole")
PART = 1 << 20


def changed(a, b):
    """(sector, before, after) of two disks of one size."""
    with open(a, "rb") as f, open(b, "rb") as g:
        at = 0
        while x := f.read(PART):
            y = g.read(PART)
            if x != y:
                for o in range(0, len(x), 512):
                    if x[o:o + 512] != y[o:o + 512]:
                        yield (at + o) // 512, x[o:o + 512], y[o:o + 512]
            at += len(x)


def main():
    work, cases, shown = Path("/root/probe-lvm"), pb.live(), {}
    print("\t".join(["break", "template", *KINDS, "whole at"]))
    for rec in pb.wanted(sys.argv[1:]):
        design, base = pb.md.broken(rec, cases), rec["base"]
        disks = pb.base_disks(design, base, work)
        if base not in shown:
            blocks = (b for v in pb.read(disks, None).values() if v for b in v[1] if b and any(b))
            shown[base] = {b[o:o + 512] for b in blocks for o in range(0, len(b), 512) if any(b[o:o + 512])}
        tmp = work / f"planted-{os.getpid()}"
        n, places = dict.fromkeys(KINDS, 0), []
        for k, (a, b) in enumerate(zip(disks, pb.edited(design, base, work, tmp))):
            for s, x, y in changed(a, b):
                kind = "free" if not any(x) else "shown" if x in shown[base] else "hidden" if pb.LINE.search(x) else "text" if sum(c in b"\n\t\0" or 32 <= c < 127 for c in x) == 512 else \
                    "field" if sum(p != q for p, q in zip(x, y)) <= 48 else "whole"
                n[kind] += 1
                if kind in ("whole", "shown"):
                    places.append(f"{k}:{s}")
        shutil.rmtree(tmp, ignore_errors=True)
        print("\t".join([pb.title(rec), rec.get("template", "-"), *(str(n[k]) for k in KINDS), " ".join(places[:12])]), flush=True)


if __name__ == "__main__":
    main()
