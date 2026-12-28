# exfat-inv-upcase-002-b0

**Facts** (generated from the build log and the tally): a 16 MiB image.

This does not hold here: An up-case table maps every character from 0000h to FFFFh. What a careless reader does with it: takes the short table because its checksum is right (characters above 007Fh then map to themselves, or index past its end) and does not find /é.bin by its name, or refuses the volume.
