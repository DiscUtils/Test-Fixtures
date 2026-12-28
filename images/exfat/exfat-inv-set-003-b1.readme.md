# exfat-inv-set-003-b1

**Facts** (generated from the build log and the tally): a 16 MiB image.

This does not hold here: SecondaryCount of a primary entry counts only secondary entries of its own set: it does not reach into the end marker, the next primary entry or past the end of the directory. What a careless reader does with it: takes the set as a slice of the directory's bytes and runs past the buffer, so it crashes or fails the listing and loses the 41 sound files of /d.
