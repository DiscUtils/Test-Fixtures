"""build.py with one addition (workaround: no host step can compute a fast-commit tail crc, and it differs in every build):
just before a FASTCOMMIT-005..008 `debugfs -f` step runs, its command file is written from the image the build has just made.
Run by the python3 shim in bin/ in place of tools/corpus/phase2/build.py."""
import struct, sys
from pathlib import Path

REPO = Path.cwd()
HERE = Path(__file__).resolve().parent
sys.path[0:0] = [str(HERE), sys.argv[1].rsplit("/", 1)[0]]
import fc  # noqa: E402

PREFIX = "catalog/ext4/designs/ext4-4k-inv-fastcommit-00"


def find(a, pred):
    for b, off, tag, ln, val, *_ in a.walk():
        if pred(b, off, tag, ln, val):
            return b, off, ln, val
    raise SystemExit("hook: the tag the edit is for is not in the fast commit area")


def edits(n, a):
    if n == "5":   # fc_ino of the first INODE tag
        b, off, _, _ = find(a, lambda b, o, t, l, v: t == 6)
        return [(b, off + 4, b"\xff\xff\xff\xff")]
    if n == "6":   # first name byte of the CREAT tag of 'subject'
        b, off, _, _ = find(a, lambda b, o, t, l, v: t == 3 and v[8:] == b"subject")
        return [(b, off + 12, b"/")]
    if n == "7":   # fc_ino of the CREAT tag of 'subject'
        b, off, _, v = find(a, lambda b, o, t, l, v: t == 3 and v[8:] == b"subject")
        assert all(struct.unpack_from("<I", val, 0)[0] != 100 for _, _, t, _, val, *_ in a.walk() if t in (1, 2, 6)), "inode 100 is used"
        return [(b, off + 8, b"\x64")]
    if n == "8":   # fc_len of the PAD that ends the first area block, shortened by 2
        b, off, ln, _ = find(a, lambda b, o, t, l, v: t == 7)
        assert b == a.first and off + 4 + ln == a.bs and ln >= 2, (b, off, ln)
        return [(b, off + 2, struct.pack("<H", ln - 2))]
    raise SystemExit("hook: no edit for this slug")


def generate(cmdfile, img):
    n = cmdfile[len(PREFIX)]
    a = fc.Area(str(img))
    if n == "4":   # the second tag made unknown; walk() stops at it, so the one tail's crc is summed here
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
        if str(x).startswith(PREFIX) and (str(x)[len(PREFIX)] in "5678" or "-valid-crc." in str(x)):
            generate(str(x), img)
    return orig(s, img, *a, **k)


build.host_argv = host_argv
sys.exit(build.main())
