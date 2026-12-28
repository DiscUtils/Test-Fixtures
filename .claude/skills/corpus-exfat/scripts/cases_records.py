"""Valid forms whose record is an edit of a plain base (records.py BASES): the edits as the record gives them."""


def images(m):
    f = m.from_record
    f("exfat-boot-root-moved", "BOOT-006", ("BOOT-008", 0), purpose="the root directory lies at cluster 100; the old one is still there under another label")
    f("exfat-boot-revision-1-01", "BOOT-006", ("BOOT-013", 0), purpose="a later minor revision")
    f("exfat-texfat-first-active", "BOOT-006", ("BOOT-014", 0), purpose="two FATs and bitmaps, the first in use, the second stale")
    f("exfat-texfat-second-active", "BOOT-006", ("BOOT-015", 0), purpose="two FATs and bitmaps, the second in use, the first stale")
    f("exfat-boot-percent-stale", "BOOT-006", ("REGION-001", 0), ("STATE-004", 1), purpose="PercentInUse says 50 on a volume that is nearly empty, with the checksum as it was")
    f("exfat-boot-backup-state", "BOOT-006", ("REGION-002", 0), purpose="the backup boot sector says dirty, failing and 90 percent in use")
    f("exfat-boot-dirty", "BOOT-006", ("STATE-001", 0), purpose="the volume is marked dirty")
    f("exfat-boot-media-failure", "BOOT-006", ("STATE-002", 0), purpose="the volume is marked as having failed")
    f("exfat-boot-flags-reserved", "BOOT-006", ("STATE-003", 1), purpose="the reserved volume flags are set, and not ClearToZero, which a reader ignores in the same way")
    f("exfat-guid-reserved", "GUID-001", ("GUID-002", 0), purpose="a volume GUID entry with other flags and reserved bytes")
    f("exfat-bitmap-in-pieces", "BITMAP-004", ("BITMAP-005", 0), purpose="the allocation bitmap's chain is not contiguous")
