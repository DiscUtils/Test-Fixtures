"""Valid forms whose record is an edit of a plain base (records.py BASES): the edits as the record gives them."""


def images(m):
    f = m.from_record
    f("exfat-val-boot-008", "EXFAT-VAL-BOOT-006", "EXFAT-VAL-BOOT-008", purpose="the root directory lies at cluster 100; the old one is still there under another label")
    f("exfat-val-boot-013", "EXFAT-VAL-BOOT-006", "EXFAT-VAL-BOOT-013", purpose="a later minor revision")
    f("exfat-val-boot-014", "EXFAT-VAL-BOOT-006", "EXFAT-VAL-BOOT-014", purpose="two FATs and bitmaps, the first in use, the second stale")
    f("exfat-val-boot-015", "EXFAT-VAL-BOOT-006", "EXFAT-VAL-BOOT-015", purpose="two FATs and bitmaps, the second in use, the first stale")
    im = f("exfat-val-boot-016", "EXFAT-VAL-BOOT-006", "EXFAT-VAL-BOOT-016", purpose="PercentInUse says 50 on a volume that is nearly empty, with the checksum as it was")
    im.ed("main boot sector (sector 0 of the main boot region)", "PercentInUse@112", "u8 50", "--sums", "main")
    f("exfat-val-boot-017", "EXFAT-VAL-BOOT-006", "EXFAT-VAL-BOOT-017", purpose="the backup boot sector says dirty, failing and 90 percent in use")
    f("exfat-val-boot-019", "EXFAT-VAL-BOOT-006", "EXFAT-VAL-BOOT-019", purpose="the volume is marked dirty")
    f("exfat-val-label-002", "EXFAT-VAL-LABEL-001", "EXFAT-VAL-LABEL-002", purpose="a volume GUID entry with other flags and reserved bytes")
    f("exfat-val-bitmap-004", "EXFAT-VAL-BITMAP-003", "EXFAT-VAL-BITMAP-004", purpose="the allocation bitmap's chain is not contiguous")
