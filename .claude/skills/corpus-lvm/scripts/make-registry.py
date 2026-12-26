#!/usr/bin/env python3
"""Writes catalog/lvm/rules.md section 8, the view keys, from the plug-in's REGISTRY (phase2.py). Run it after a change of a view key.
Usage: python make-registry.py [--catalog DIR]    --catalog: the folder with rules.md (default catalog/lvm here)"""
import argparse
import sys
from pathlib import Path

REPO = next(p for p in Path(__file__).resolve().parents if (p / "tools" / "corpus").is_dir())
sys.path.insert(0, str(REPO / "tools" / "corpus" / "phase2"))
import formats  # noqa: E402

TEXT = """## 8. Scoped view keys

The fixture view's keys that only LVM2 has (`_shared/fixture.md` section 4). The table is generated from the plug-in's registry by
`.claude/skills/corpus-lvm/scripts/make-registry.py`; do not edit it by hand.

- **Paths.** An LV is `/<vg>/<lv>`, hidden sub-LVs too, without the brackets of `lvs`; a volume group is `/<vg>`; the PV on image file N
  is `/@pv<N>`. A reader is judged by an LV's `size` and `content`. A hidden sub-LV or a pool has `content` null.
- **Content** is the SHA-256 of every byte of the activated LV. `holes` is always empty: a block device has none.
- **Left out** because it changes from run to run: device numbers, open counts, cache hit counters and the progress of a sync.
- **Kind** is `named` (a word lvm2 prints), `number`, `text` or `object` (a list or a structure).
- **Source** is `reader`: lvm2 and device-mapper of the pinned kernel, in the VM. The second oracle is
  `tools/corpus/common/lvmdisk.py`, our own reader of the raw disks: it compares the LVs there are, their size, UUID, segment count
  and content hash, the group's UUID, seqno and extent size, and the PV UUIDs.

| Key | Meaning | Kind | Encoding | Source |
|---|---|---|---|---|
"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--catalog", type=Path, default=REPO / "catalog" / "lvm")
    a = ap.parse_args()
    rows = [f"| `{k}` | {m} | `{kind}` | {enc} | `{src}` |\n" for k, (m, kind, enc, src) in sorted(formats.load("lvm").REGISTRY.items())]
    p = a.catalog / "rules.md"
    t = p.read_text(encoding="utf-8")
    at = t.index("## 8. Scoped view keys")
    end = t.find("\n## ", at + 5)
    p.write_text(t[:at] + TEXT + "".join(rows) + (t[end:] if end > 0 else ""), encoding="utf-8", newline="\n")
    print(f"rules.md section 8: {len(rows)} keys")


if __name__ == "__main__":
    main()
