# exfat-inv-upcase-003-b0

**Facts** (generated from the build log and the tally): a 16 MiB image.

This does not hold here: No identity run of a compressed up-case table goes past character FFFFh. What a careless reader does with it: expands the run past its 65536-entry table and crashes or fails the open.
