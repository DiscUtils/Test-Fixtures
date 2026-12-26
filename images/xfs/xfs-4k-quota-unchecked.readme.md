# xfs-4k-quota-unchecked

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, clean.

User quota accounting on, with enforcement and the checked bit clear, as a crash in the first quotacheck leaves it: the next mount with quota recounts and writes.

A mount with quota counts everything again before it trusts the records. A reader of the files need not care.
