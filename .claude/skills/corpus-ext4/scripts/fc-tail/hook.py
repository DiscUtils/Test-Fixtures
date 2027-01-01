"""build.py with one addition (workaround: no host step can compute a fast-commit tail crc, and it differs in every build):
just before the `debugfs -f` step of a design of EDITS runs, its command file is written from the image the build has just made.
Run by the python3 shim in bin/ in place of tools/corpus/phase2/build.py."""
import struct, sys
from pathlib import Path

REPO = Path.cwd()
HERE = Path(__file__).resolve().parent
sys.path[0:0] = [str(HERE), sys.argv[1].rsplit("/", 1)[0]]
import fc  # noqa: E402

PREFIX = "catalog/ext4/designs/"
EDITS = {"ext4-chk-fastcommit-044": "unknown-tag", "ext4-chk-fastcommit-043": "head-feature"}


def find(a, pred):
    for b, off, tag, ln, val, *_ in a.walk():
        if pred(b, off, tag, ln, val):
            return b, off, ln, val
    raise SystemExit("hook: the tag the edit is for is not in the fast commit area")


def edits(n, a):
    if n == "head-feature":   # bit 0 of fc_features of the HEAD tag
        b, off, _, _ = find(a, lambda b, o, t, l, v: t == 9)
        return [(b, off + 4, b"\x01")]
    raise SystemExit("hook: no edit for this slug")


def generate(cmdfile, img):
    n = EDITS[cmdfile[len(PREFIX):].split(".")[0]]
    a = fc.Area(str(img))
    if n == "unknown-tag":   # the second tag made unknown; walk() stops at it, so the one tail's crc is summed here
        d = a.block(a.first)
        d[12:14] = b"\x7f\x7f"
        cur = 0
        while struct.unpack_from("<H", d, cur)[0] != 8:
            cur += 4 + struct.unpack_from("<H", d, cur + 2)[0]
        crc = fc.crc32c(0, d[:cur + 8])
        lines = [f"zap_block -f <8> -o 12 -l 2 -p 127 {a.first}"]
        lines += [f"zap_block -f <8> -o {cur + 8 + i} -l 1 -p {x} {a.first}" for i, x in enumerate(struct.pack("<I", crc))]
        (REPO / cmdfile).write_text("\n".join(lines) + "\n", newline="\n")
        print(f"hook: {Path(cmdfile).name}: tag at 12 made 0x7f7f; tail crc field at {cur + 8}: 0x{crc:08x}")
        return
    ed = edits(n, a)
    # the first tail at or behind the edit, with the edit applied, is the one whose crc covers it
    eb, eo = ed[0][0], ed[0][1]
    for b, off, tag, _, _, crc, stored, tid in a.walk(ed):
        if tag == 8 and (b, off) > (eb, eo):
            break
    else:
        raise SystemExit("hook: no tail behind the edit")
    lines = []
    for bl, o, v in ed + [(b, off + 8, struct.pack("<I", crc))]:
        lines += [f"zap_block -f <8> -o {o + i} -l 1 -p {x} {bl}" for i, x in enumerate(v)]
    (REPO / cmdfile).write_text("\n".join(lines) + "\n", newline="\n")
    print(f"hook: {Path(cmdfile).name}: edit block {eb} offset {eo} {ed[0][2].hex()}; tail crc field block {b} offset {off + 8}: "
          f"0x{stored:08x} -> 0x{crc:08x}")


sys.argv = sys.argv[1:]
import build  # noqa: E402
orig = build.host_argv


def host_argv(s, img, *a, **k):
    for x in s["argv"]:
        if str(x).startswith(PREFIX) and str(x).endswith(".debugfs") and str(x)[len(PREFIX):].split(".")[0] in EDITS:
            generate(str(x), img)
    return orig(s, img, *a, **k)


build.host_argv = host_argv
sys.exit(build.main())
