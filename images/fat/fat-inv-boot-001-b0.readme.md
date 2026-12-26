# fat-inv-boot-001-b0

**Facts** (generated from the build log and the tally): a 16 MiB image.

FAT16: the extended boot signature is 0, so the bytes behind it are no serial number and no label. What a careless reader does with it: gives the boot sector's label whatever the signature.
