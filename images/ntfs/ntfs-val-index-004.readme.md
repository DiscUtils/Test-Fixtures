# ntfs-val-index-004

**Facts** (generated from the build log and the tally): a 16 MiB image.

A folder made with ntfs-3g in which 100 consecutive of 500 names were deleted, leaving free index blocks that still hold entries of deleted names before their end entry (NTFS-VAL-INDEX-004). The Sleuth Kit lists 14 of those names as live files, while Windows Server 2025 lists the 400 live ones only. Windows itself leaves no entries before the end entry of the blocks it frees, which is why this image comes from Linux.
