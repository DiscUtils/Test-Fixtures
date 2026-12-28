# exfat-inv-upcase-001-b0

**Facts** (generated from the build log and the tally): a 16 MiB image.

This does not hold here: TableChecksum of the Up-case Table entry is the checksum of the DataLength bytes of the up-case table. What a careless reader does with it: uses the changed table unverified and does not find /a.bin by its name, or refuses the volume because the checksum fails.
