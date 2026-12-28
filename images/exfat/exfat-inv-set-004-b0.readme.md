# exfat-inv-set-004-b0

**Facts** (generated from the build log and the tally): a 16 MiB image.

This does not hold here: The entry directly after a File entry is its Stream Extension (type C0h). What a careless reader does with it: takes size and first cluster from whatever entry is second, without checking its type, and returns /a.bin as if sound.
