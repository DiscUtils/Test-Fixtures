# xfs-4k-ftype-unannounced

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, crc, lazysbcount, projid32; an internal log of 16384 blocks, clean.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. XFS-DIR-121: xfs:sb.version=5 & !xfs:sb.incompat.ftype & !xfs:sb.features2_bit.ftype & xfs:dir.ftype_unannounced. The mistake it shows: goes by the feature bits, which announce no type byte, and gets wrong inode numbers and names, or refuses the folder, as Linux does today; right for a reader that means to read past volumes are the names, with a type byte skipped. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

A version 5 volume made by an unreleased mkfs.xfs of 2013 and written by Linux 4.1. That kernel wrote a type byte behind each name although no feature bit of the volume announces one.

Linux today takes the entries as the feature bits say, finds the root folder damaged and refuses the volume. Linux 4.1 reads it in full.
