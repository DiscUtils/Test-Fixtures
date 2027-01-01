# partitions-grd-mbr-028

**Facts** (generated from the build log and the tally): a 64 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. PARTITIONS-GRD-MBR-028: 47104+446=00x16 47104+462=00000000050000000038000000380000. The mistake it shows: Never ends, reading LBA 47104 for ever. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

This does not hold here: no link of an EBR chain names the EBR it is in or an earlier EBR of the chain. What a careless reader does with it: never ends, reading LBA 47104 for ever.

The right list was read from this disk by Linux and by libblkid, libfdisk, parted, grub, sleuthkit.
