#!/usr/bin/env python3
"""That the tally reads the disk: bytes of a stored image are changed one place at a time, and the cases that it then finds must change as said here.

    prove-tally.py          a line for each change on fat-val-16-plain; exit 1 when one does something else

In WSL, from the repository root. Python 3.9+, standard library only."""
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[3] / "tools" / "corpus" / "common")]
import fixturelib as fl  # noqa: E402
import tally  # noqa: E402
import tally_fat  # noqa: E402

PROOFS = (   # the edit, a case that it must bring, one that it must take away
    (["set", "entry:/README.TXT+attr", "0x01"], "FAT-VAL-ATTR-002", None),
    (["put", "bpb+bootsig", "28"], "FAT-VAL-BOOT-007", "FAT-VAL-BOOT-005"),
    (["fat", "0", "0xfffa"], "FAT-DMG-CHAIN-023", None),
    (["put", "slot:/After the big one.data:1+13", "00"], "FAT-VAL-LFN-012", None),
    (["text", "bpb+fstype", "8", "OTHER"], "FAT-VAL-BOOT-011", None))


def held(img):
    facts, rules = tally_fat.facts(str(img)), tally.load_rules("fat")
    return {c for c, (r, _) in rules.items() if r != "-" and tally.evaluate_all(tally.parse(r), facts, tally_fat.VOLUME_PREFIXES)}


def main():
    bad = 0
    with tempfile.TemporaryDirectory(prefix="prove-") as work:
        raw = fl.unpack_image(fl.image_dir("fat") / "fat-val-16-plain-img0.vhdx", Path(work) / "raw")
        first, copy = held(raw), Path(work) / "copy"
        for edit, comes, goes in PROOFS:
            subprocess.run(["cp", "--sparse=always", str(raw), str(copy)], check=True)
            subprocess.run([sys.executable, str(HERE / "fatedit.py"), str(copy), *edit], check=True)
            now = held(copy)
            good = now != first and (not comes or comes in now - first) and (not goes or goes in first - now)
            bad += not good
            print(f"{'right' if good else 'WRONG'}: {' '.join(edit)}: comes {' '.join(sorted(now - first)) or '-'}; goes {' '.join(sorted(first - now)) or '-'}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
