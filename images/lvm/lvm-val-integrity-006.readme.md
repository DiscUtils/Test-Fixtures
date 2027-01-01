# lvm-val-integrity-006

**Facts** (generated from the build log and the tally): a 9 GiB image.

The superblock says an interleave of 2^31 sectors, the most dm-integrity takes, so the tags of the first area fill 8 GiB and the data begins behind them. A reader that looks for it after the journal finds tags and zeros. The disk is sparse: what it holds is the superblock, the journal, 4 MiB of data and their tags.

lvm2 does not start the volume, as it builds no table without a metadata device. With the table that wrote it, loaded again read-only from the stored image, Linux 7.3 returns every byte that was written (`catalog/lvm/direct-tables.tsv`).
