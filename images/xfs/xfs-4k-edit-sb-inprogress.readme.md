# xfs-4k-edit-sb-inprogress

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, clean.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. XFS-SB-080: xfs:sb.inprogress>0. The mistake it shows: Opens the volume and shows its file as if nothing was wrong. What it shows is the lenient answer, so only a test that asks for the strict one finds this; right there is a refusal. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

The superblock says that it is still being written: `sb_inprogress` is 1, the value mkfs writes first and clears at its end. Everything else on the volume is complete, but Linux refuses to mount it.

A reader that ignores this field opens a volume that may be half made.
