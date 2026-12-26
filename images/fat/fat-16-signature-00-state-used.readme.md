# fat-16-signature-00-state-used

**Facts** (generated from the build log and the tally): a 16 MiB image.

FAT16 with the extended boot signature 0x00: other bytes stand where the state and the serial number are read. What a careless reader does with it: gives the serial number only with signature 0x28 or 0x29.
