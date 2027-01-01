# exfat-dmg-label-013

**Facts** (generated from the build log and the tally): a 16 MiB image.

This does not hold here: CharacterCount of the Volume Label entry is at most 11. What a careless reader does with it: fails the whole open or listing because of the long label, or overruns an 11-unit buffer. A right reader returns the 15 characters, or an error for the label alone.
