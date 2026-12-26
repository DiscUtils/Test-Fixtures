#!/usr/bin/env python3
"""`$BREAK` in a design: the edits of a break file (catalog/xfs/breaks/), made by run-break.py's own `edit`, so that the image is the one
the catalog run looked at. Usage: break-edit.py '{"edits": [...], "crc": "recompute"|"stale"|"force"}' IMAGE [RT_IMAGE]
With RT_IMAGE the edits see the realtime device behind the end of the image, as a base of run-break.py has it.
The log of a corpus volume starts with the boot that made /cases, which a base of run-break.py does not have: `"rec": "first"` or a number
above 0, and the items an edit can name, count from the records behind it. `"nth": "mid"` is the middle one of the items that match, so that the log has
whole transactions before the damage and behind it.
Prints what changed, as run-break.py does; an edit that changes nothing, or a word run-break.py does not know, ends it with an error."""
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[4] / "tools" / "corpus" / "common"))
import memlimit  # noqa: E402,F401


def corpus_log(rb):
    """run-break.py's Log for a volume with earlier mounts: SKIP, set from the log before the first edit, is the number of its last unmount
    record that something follows (mkfs's own, record 0, in a base of run-break.py)."""
    class Log(rb.Log):
        SKIP = None

        def __init__(self, img):
            super().__init__(img)
            if Log.SKIP is None:
                ends = [n for n, r in enumerate(self.recs[:-1]) if r["ops"] == 1 and self.data(n)[9] & 0x20]   # one op, XLOG_UNMOUNT_TRANS
                Log.SKIP = max(ends, default=0)

        def rec(self, r):
            if isinstance(r, str) and r.startswith("first") or isinstance(r, int) and r > 0:
                return super().rec(r) + Log.SKIP
            return super().rec(r)

        def find(self, e, val):
            if e.get("nth") != "mid":
                return super().find(e, val)
            n = 0
            while True:   # the count of the items that match is run-break.py's own to know
                try:
                    super().find({**e, "nth": n}, val)
                except SystemExit:
                    break
                n += 1
            return super().find({**e, "nth": n // 2}, val)

        def items(self):
            return [i for i in super().items() if i["regs"][0]["op"][0] > Log.SKIP]
    return Log


def copy(a, b, start, to):
    """The bytes of a from `start` on into b at `to`; a block of zeros that is zeros there is left out."""
    with open(a, "rb") as f, open(b, "r+b") as g:
        f.seek(start)
        while part := f.read(1 << 20):
            g.seek(to)
            if part.strip(b"\0") or g.read(len(part)).strip(b"\0"):
                g.seek(to)
                g.write(part)
            to += len(part)
        g.truncate(max(to, g.seek(0, 2)))


def main():
    if len(sys.argv) not in (3, 4):
        sys.exit(__doc__)
    spec = importlib.util.spec_from_file_location("run_break", Path(__file__).resolve().parent / "run-break.py")
    rb = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(rb)
    rb.Log = corpus_log(rb)
    x = json.loads(sys.argv[1])
    if not x.get("edits") or set(x) - {"edits", "crc"}:
        sys.exit("break-edit: edits and crc, and at least one edit")
    if any("word" in e for e in x["edits"]):
        rb.Log.SKIP = 0   # run-break.py finds the record itself, by its place in the whole log
    img, rt = Path(sys.argv[2]), Path(sys.argv[3]) if len(sys.argv) == 4 else None
    end = img.stat().st_size
    if rt:
        copy(rt, img, 0, end)
    before = img.with_name(img.name + ".before")
    subprocess.run(["cp", "--sparse=always", str(img), str(before)], check=True)
    lines = "\n".join(rb.edit(img, {"id": "break", **x}))
    print(lines)
    said = Path(__file__).resolve().parents[4] / ".corpus-work" / "xfs" / "edits" / f"{img.name}.txt"   # break-text.py tells the readme from it
    said.parent.mkdir(parents=True, exist_ok=True)
    said.write_text(lines + "\n", encoding="utf-8")
    undo = [[at, old.hex()] if at < end else [at - end, old.hex(), "realtime"] for at, old, _ in rb.ranges(before, img)]
    if rt:
        size = rt.stat().st_size
        copy(img, rt, end, 0)
        with open(rt, "r+b") as f:
            f.truncate(size)
        with open(img, "r+b") as f:
            f.truncate(end)
    before.unlink()
    Path(str(img) + ".undo.json").write_text(json.dumps(undo), encoding="utf-8")   # what stood there: trusting-reader.py compares with the sound volume


if __name__ == "__main__":
    main()
