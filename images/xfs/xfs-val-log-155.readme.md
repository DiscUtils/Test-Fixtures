# xfs-val-log-155

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 4 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, lazysbcount, projid32; an internal log of 1024 blocks, zeroed.

This disk holds a log whose cycle number has wrapped from 0xFFFFFFFF to 0, a form no driver run reaches (2^32 passes over the log; Linux 7.3 crashed at the wrap when the build tried). Block 0 of the log carries cycle 0, so Linux takes the whole log for zeroed and replays nothing, although a transaction across the wrap has one more time change of the subject. A reader that counts on after 0xFFFFFFFF replays it and shows the subject's times one second later (1000000092). It replaces the disk of XFS-VAL-LOG-050, whose log held no wrap.
