"""The text facts of lvmdisk.Text added for the leniency cases (backslash, scalar_list, uuid_dashes, format_caps, discards_caps,
segment_type_unknown). Run: python -m unittest tools/corpus/common/tests/test_lvmdisk_text_facts.py (from the repository root)."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import lvmdisk as ld  # noqa: E402

BASE = (b'vg {\nid = "000000-0000-0000-0000-0000-0000-000001"\nformat = "lvm2"\nstatus = ["RESIZEABLE", "READ"]\n'
        b'physical_volumes {\npv0 {\nid = "000000-0000-0000-0000-0000-0000-000002"\nstatus = ["ALLOCATABLE"]\n}\n}\n'
        b'logical_volumes {\ntp {\nsegment1 {\ntype = "thin-pool"\ndiscards = "passdown"\n}\n}\n}\n}\n')


def counts(data):
    t = ld.Text(data)
    t.parse() if hasattr(t, "parse") else None
    return t.count


class TextFacts(unittest.TestCase):
    def test_none_in_a_plain_text(self):
        c = counts(BASE)
        for k in ("backslash", "scalar_list", "uuid_dashes", "format_caps", "discards_caps", "segment_type_unknown"):
            self.assertEqual(c[k], 0, k)

    def test_each_form(self):
        for k, (old, new) in {"backslash": (b'"READ"', b'"RE\\AD"'), "scalar_list": (b'["ALLOCATABLE"]', b'"ALLOCATABLE"'),
                              "uuid_dashes": (b"000000-0000-0000-0000-0000-0000-000002", b"0000000-000-0000-0000-0000-0000-000002"),
                              "format_caps": (b'"lvm2"', b'"LVM2"'), "discards_caps": (b'"passdown"', b'"PASSDOWN"'),
                              "segment_type_unknown": (b'"thin-pool"', b'"nosuchtype"')}.items():
            self.assertEqual(counts(BASE.replace(old, new))[k], 1, k)

    def test_vdo_bool_and_raids(self):
        t = BASE.replace(b'discards = "passdown"', b'use_kernel_format = 2\nraids = ["r_rmeta_0", "r_rimage_0", "r_rimage_1"]')
        c = counts(t)
        self.assertEqual((c["vdo_bool_other"], c["raids_no_rmeta"]), (1, 1))
        c = counts(BASE.replace(b'discards = "passdown"', b'use_kernel_format = 1\nraids = ["r_rmeta_0", "r_rimage_0"]'))
        self.assertEqual((c["vdo_bool_other"], c["raids_no_rmeta"]), (0, 0))


if __name__ == "__main__":
    unittest.main()
