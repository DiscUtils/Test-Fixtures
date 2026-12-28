# exfat-inv-label-003-b0

**Facts** (generated from the build log and the tally): a 16 MiB image.

This does not hold here: CharacterCount of the Volume Label entry is at most 11. What a careless reader does with it: returns the 15 characters as the label (relan's tools do), fails the whole open or listing, or overruns an 11-unit buffer.
