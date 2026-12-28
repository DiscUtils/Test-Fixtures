# exfat-boot-flags-reserved

**Facts** (generated from the build log and the tally): a 16 MiB image.

The reserved volume flags are set, and not ClearToZero, which a reader ignores in the same way. What a careless reader does with it: compares the whole flag word with zero: reports the volume dirty or refuses it as damaged. The spec says an implementation shall clear ClearToZero before modifying (3.1.13.4); Linux neither clears it nor the reserved bits and writes them back unchanged. Reserved bits are one field group: one record.
