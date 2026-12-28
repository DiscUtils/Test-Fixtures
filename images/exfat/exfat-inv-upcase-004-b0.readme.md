# exfat-inv-upcase-004-b0

**Facts** (generated from the build log and the tally): a 16 MiB image.

This does not hold here: The first 128 mappings of the up-case table are the mandatory ones. What a careless reader does with it: up-cases ASCII itself and ignores the table, so its hash for /a.bin differs from the stored one and the file is not found by name, or it opens A.BIN, which the reference reader does not find.
