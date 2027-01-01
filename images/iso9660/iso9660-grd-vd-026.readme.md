# iso9660-grd-vd-026

**Facts** (generated from the build log and the tally): an image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. ISO9660-GRD-VD-026: primary descriptor: logical block size = both16 0; sector 0: a copy of the folder SUB in the system area = copy: the 2048 bytes of sector 19 (the folder SUB) of the base. The mistake it shows: A reader divides by the block size 0, loops or reads at wrong offsets and returns garbage instead of an error.

This does not hold here: The logical block size of the primary volume descriptor is a power of two from 512 (2^(n+9), n>=0) up to the logical sector size (2048).
