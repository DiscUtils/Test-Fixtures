#!/usr/bin/env python3
"""Whether an image exposes a wrong reader, and does not only hold the form (corpus-build section 1). Two keys of a design:

  "shows"  {case: line}: what the likely mistake of a reader is, and what it returns from this image
  "stale"  {path of the view: what lay there}: files with blocks that a reader must not return (an unwritten extent, a block behind the end), which
           held other data before. observe.py reads the raw blocks (stale_problems): zeros there would hide a reader that returns them.

Usage (from the repository root):
    exposes.py SLUG     exit 1 when the design has no "shows" line for one of its cases and the fixture is not built yet, naming them;
                        for a fixture that is there the line starts with `look:`, exit 0. 2: could not run.
build-design.sh runs it before it builds anything. Python 3.9+, standard library only."""
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
UNIT = 512   # the smallest block


def unsaid(fx):
    """The cases of the design's steps, sorted, that have no "shows" line."""
    aimed = {c for k in ("source", "steps") for s in fx.get(k) or [] for c in s.get("case") or []}
    if "closed" in fx:   # no steps: the design names its cases
        aimed |= set(fx.get("cases") or [])
    shows = fx.get("shows") or {}
    return sorted(c for c in aimed if not str(shows.get(c) or "").strip()), len(aimed)


def fiemap_unread(line, fs):
    """[(byte offset on the disk, length)] of what the file's extents (the view's `<fs>:fiemap`) hold and no read returns: unwritten extents,
    and the whole blocks behind the end."""
    block, size, out = line.get(f"{fs}:blksize") or 4096, line.get("size") or 0, []
    for e in line.get(f"{fs}:fiemap") or []:
        if {"data_inline", "unknown", "delalloc", "encoded"} & set(e["flags"]):
            continue
        skip = 0 if "unwritten" in e["flags"] else max(0, -(-size // block) * block - e["logical"])
        if skip < e["length"]:
            out.append((e["physical"] + skip, e["length"] - skip))
    return out


def stale_problems(design, lines, unread, disks):
    """One text for each file of the design's "stale" where less than half of its unread blocks hold a byte that is not zero: another block
    allocator, or a zeroing, undid it. lines: {path: view line}; unread(line): [(disk number, offset, length)] (Format.unread_blocks);
    disks: the raw disks in order."""
    out = []
    for path, what in (design.get("stale") or {}).items():
        units = held = 0
        for n, offset, length in unread(lines[path]) if path in lines else []:
            with open(disks[n], "rb") as f:
                f.seek(offset)
                while length > 0:
                    data = f.read(min(length, 1 << 20))
                    if not data:
                        break
                    length -= len(data)
                    parts = [data[i:i + UNIT] for i in range(0, len(data), UNIT)]
                    units, held = units + len(parts), held + sum(bool(p.strip(b"\0")) for p in parts)
        if not units or held * 2 < units:
            why = f"{held} of {units} sectors hold old bytes" if units else "it has no such block" if path in lines else "the view has no such file"
            out.append(f"stale data: {path}: under what no read returns, {what} should lie: {why}")
    return out


def main():
    if len(sys.argv) != 2:
        print(__doc__, file=sys.stderr)
        return 2
    slug = sys.argv[1]
    fs = slug.split("-")[0]
    try:
        cases, n = unsaid(json.loads((REPO / "catalog" / fs / "designs" / f"{slug}.json").read_text(encoding="utf-8")))
    except (OSError, ValueError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    if not cases:
        return 0
    old = (REPO / "images" / fs / f"{slug}.build.json").is_file()   # built before; a new fixture has none until its design is complete
    print(f'{"look: " if old else ""}"shows" has no line for {len(cases)} of {n} case(s): {", ".join(cases[:8])}{", ..." if len(cases) > 8 else ""}')
    return 0 if old else 1


if __name__ == "__main__":
    sys.exit(main())
