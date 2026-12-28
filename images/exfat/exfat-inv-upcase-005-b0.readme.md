# exfat-inv-upcase-005-b0

**Facts** (generated from the build log and the tally): a 16 MiB image.

This does not hold here: DataLength of the Up-case Table entry is not zero. What a careless reader does with it: divides by or allocates zero bytes and fails, or refuses the volume; or is left with no table to fold with and does not find /a.bin as A.BIN.
