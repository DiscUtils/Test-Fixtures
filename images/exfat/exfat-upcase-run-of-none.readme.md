# exfat-upcase-run-of-none

**Facts** (generated from the build log and the tally): a 64 MiB image.

The up-case table: a run of no characters. What a careless reader does with it: reads the count with a count-down loop that wraps at 0, or takes the two words as literal mappings: the mappings after it shift or become identity, and a name opened in another case is not found. The run sits after 'a', so both faults leave b.bin unfindable as B.BIN.
