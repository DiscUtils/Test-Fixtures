# exfat-inv-set-003-b0

**Facts** (generated from the build log and the tally): a 16 MiB image.

This does not hold here: SecondaryCount of a primary entry counts only secondary entries of its own set: it does not reach into the end marker, the next primary entry or past the end of the directory. What a careless reader does with it: skips SecondaryCount entries blindly and swallows /b.bin.
