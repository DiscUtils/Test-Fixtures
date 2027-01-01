# lvm-val-integrity-internal

**Facts** (generated from the build log and the tally): a 600 MiB image.

Here the superblock, the journal and the tags lie on the data volume itself, between the data. A reader that starts at the first sector returns metadata.

lvm2 starts none of these volumes, as it builds no table without a metadata device. With the table that wrote it, loaded again read-only from the stored image, Linux 7.3 returns every byte that was written (`catalog/lvm/direct-tables.tsv`).
