# ntfs-val-compress-005

**Facts** (generated from the build log and the tally): an image.

An edit of ntfs-val-lnx-compressed for NTFS-VAL-COMPRESS-005: a chunk is shorter than the unit, which is valid. A reader that does not fill the rest with zeros shows bytes left from the unit before. Windows Server 2025 returns the 100 bytes of the chunk and then zeros.
