# exfat-large-sectors

**Facts** (generated from the build log and the tally): a 3 TiB image.

Files whose clusters lie past sector 2^32 of the volume. What a careless reader does with it: a reader truncates a sector number or byte offset to 32 bits and returns wrong content, wrong size or an I/O error. Linux keeps sector numbers and byte positions 64-bit, and fsck.exfat likewise. The exact cluster of the small file is for Phase 2 to read from the dump.
