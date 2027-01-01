#!/usr/bin/env python3
"""A sibling for each reader with a mistake that shows a valid case: a volume with the structure that the mistake is about and without the case's value, which that reader
reads as the right one does. Without one it may differ everywhere, and then it proves nothing (corpus-build, "When a wrong reader proves an image").

    siblings.py [SLUG|PATTERN* ...]      after `make-designs.py try --keep` of the valid images; in WSL, from the repository root. Writes catalog/fat/siblings.tsv

The sibling is the image itself outside the folders of the cases with this mistake, else another valid image of the same FAT type, read with the same options. `NEEDS` says what
it must hold; a volume parameter (`files and folders`) may have its sibling in another FAT type. The column `refusal` has the words of a reader that refuses the volume. When they are
those of a check that the right reader has too, a careless reader would lack it: what it then shows is said behind them, and `the same` proves nothing. Python 3.9+, standard library only."""
import fnmatch
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
sys.path[:0] = [str(HERE), str(REPO / "tools" / "corpus" / "phase2"), str(REPO / "tools" / "corpus" / "common")]
from fatread import Eio, Reader  # noqa: E402
from wrongreaders import design_options, differences, folder  # noqa: E402

WORK, CATALOG = Path("/root/fat-trial"), REPO / "catalog" / "fat"
FIRST = ("fat-val-{}-plain", "fat-val-{}-long-names", "fat-val-{}-folders", "fat-val-{}-files", "fat-val-{}-chains", "fat-val-label-002", "fat-val-{}-short-names",
         "fat-val-{}-attributes", "fat-val-{}-times")


OWN_CHECKS = ("reserved", "root entries", "data starts behind the volume", "too many clusters", "a free cluster", "cluster number", "loop", "the chain is too short")


def base(p):
    return p.rsplit("/", 1)[-1]


def files(t):
    return {p: o for p, o in t.items() if o["type"] == "file" and not o.get("error")}


NEEDS = (    # the starts of the mistakes' names, what the volume must hold, a test of the right reader's result (volume, tree)
    (("label-shown",), "a label in the root, and files", lambda v, t: v["label"] and files(t)),
    (("label", "no-name", "blank-is"), "a label in the root", lambda v, t: v["label"]),
    (("long", "slot", "sum-", "orphan", "name-", "surrogate", "lone-"), "a long name",
     lambda v, t: any(o.get("short") not in (None, base(p)) and len(base(p)) > 12 for p, o in t.items())),
    (("info",), "FAT32 with files", lambda v, t: v["bits"] == 32 and files(t)),
    (("chain", "end-", "loop", "free-link", "bad-link", "contiguous", "short-chain", "whole-chain", "shared", "size-from", "fat12-", "fat32-", "cluster", "last-cluster",
      "no-chain", "second-fat", "active-fat"), "a file of several clusters", lambda v, t: any(o["size"] > 2 * v["cluster_size"] for o in files(t).values())),
    (("dir-", "folder", "dots", "dotdot", "root-region"), "a folder in a folder, with a file", lambda v, t: any(p.count("/") > 2 for p in files(t))),
    (("",), "files and folders", lambda v, t: len(files(t)) > 4),
)

LACKS_A_TYPE = ("jump-3c-only", "fatlen-16-only", "fatlen-32-first", "reserved-is-1")      # readers of FAT32 alone or of FAT12/16 alone: a volume of the other says nothing
# what these readers show hangs on the second in which a build wrote its files, so a trial image says nothing: the first sibling among the stored images (2026-12-23), or none
BY_THE_CLOCK = {"seconds-plain": None, "created-from-written": None, "tenths-ignored": None, "tenths-as-tenths": None, "tenths-below-100": "fat-val-dir-014"}

NEEDS_ALL = NEEDS[-1][1:]


def needs(m):
    return next(x[1:] for x in NEEDS if m.startswith(x[0]))


def main():
    want = sys.argv[1:]
    kinds = [x.split("\t") for x in (CATALOG / "proof-kinds.tsv").read_text(encoding="utf-8").splitlines()[1:]]
    rows = [x for x in (y.split("\t") for y in (CATALOG / "fixture-plan.tsv").read_text(encoding="utf-8").splitlines()[1:]) if x[1] and x[0].split("-")[1] == "VAL"]
    where, bits, rights, designs = {}, {}, {}, {}
    for cid, slug, vol, _how, _proof, mistakes, *_ in rows:
        bits[slug] = vol
        for m in mistakes.split():
            where.setdefault((slug, m), []).append(cid)

    def design(s):
        if s not in designs:
            designs[s] = json.loads((CATALOG / "designs" / f"{s}.json").read_text(encoding="utf-8"))
        return designs[s]

    def right(s, opts):
        k = s, str(opts)
        if k not in rights:
            if len(rights) > 400:
                rights.clear()
            rights[k] = Reader(WORK / f"{s}.img", opts).all()
        return rights[k]

    def holds(test, r, but=lambda p: False):
        return "refused" not in r and test(r["volume"], {p: o for p, o in r["tree"].items() if not but(p)})
    out, none = ["image\tmistake\tcases\tsibling\tholds\trefusal"], 0
    for slug, m, _kind in kinds:
        if (slug, m) not in where or want and not any(fnmatch.fnmatch(slug, w) for w in want):
            continue
        opts, (what, test) = design_options(design(slug)), needs(m)
        mine, cases = right(slug, opts), " ".join(where[slug, m])
        if "refused" in mine:
            out.append("\t".join([slug, m, cases, "-", "Linux refuses the volume", ""]))
            continue
        diff = differences(WORK / f"{slug}.img", opts, [m], mine)
        refusal = diff["refused"][1].get("refused", "") if "refused" in diff else ""
        if refusal in OWN_CHECKS:
            r = Reader(WORK / f"{slug}.img", opts, [m])
            r.lax = True
            b = r.all()
            refusal += "; without that check: " + (b["refused"] if "refused" in b else "other data" if files(b["tree"]) != files(mine["tree"]) else "the same")
        own = [f"/cases/{folder(c, design(slug))}" for c in where[slug, m]]

        def inside(p, own=own):
            return any((p + "/").startswith(o + "/") for o in own)
        got = None
        if all(o in mine["tree"] for o in own) and all(map(inside, diff)) and holds(test, mine, inside):
            got = "itself, outside the case"
        if not got and m in BY_THE_CLOCK:
            got = BY_THE_CLOCK[m]
        order = [t.format(bits[slug][3:]) for t in FIRST]
        for s in [s for s in order if s in bits] + sorted((s for s in bits if s not in order and (bits[s] == bits[slug] or needs(m) == NEEDS_ALL)), key=lambda s: (bits[s] != bits[slug], s)):
            if got or m in BY_THE_CLOCK:
                break
            img = WORK / f"{s}.img"
            if m in LACKS_A_TYPE and (bits[s] == "FAT32") != (bits[slug] == "FAT32"):
                continue
            if s == slug or not img.is_file() or img.stat().st_size > 1 << 30:
                continue
            r = right(s, opts)
            try:
                if holds(test, r) and not differences(img, opts, [m], r):
                    got = s
            except Eio:                                        # the reader gives up on that volume: no sibling
                pass
        none += got is None
        out.append("\t".join([slug, m, cases, got or "NO SIBLING", what, refusal]))
    if want:
        print("\n".join(out[1:]))
    else:
        (CATALOG / "siblings.tsv").write_text("\n".join(out) + "\n", encoding="utf-8", newline="\n")
    print(f"{len(out) - 1} pairs of an image and a mistake, {none} without a sibling")


if __name__ == "__main__":
    sys.exit(main())
