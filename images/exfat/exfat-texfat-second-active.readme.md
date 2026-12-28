# exfat-texfat-second-active

**Facts** (generated from the build log and the tally): a 16 MiB image.

Two FATs and bitmaps, the second in use, the first stale. What a careless reader does with it: always uses the First FAT and returns the bytes of /b.bin as the second half of /a.bin. The specification has every implementation use the active copy (3.1.13.1).
