# exfat-texfat-first-active

**Facts** (generated from the build log and the tally): a 16 MiB image.

Two FATs and bitmaps, the first in use, the second stale. What a careless reader does with it: takes the last FAT or bitmap it finds, or refuses two FATs and returns the bytes of /b.bin as the second half of /a.bin, or no volume. The specification has every implementation use the active copy (3.1.13.1). Linux reads it right; fsck.exfat, relan and FatFs refuse two FATs. fsck.exfat -y ends with exit 4, as the backup region says the same. No open writer makes a TexFAT volume.
