# lvm-val-integrity-005

**Facts** (generated from the build log and the tally): a 128 MiB image.

Here every tag stands in the metadata of its own sector, so there is no journal, and the data follows the superblock at once. The disk below is a second dm-integrity device, which the text names as `_iorig`; its key `internal_hash` says `none`, since the text has no way to leave the hash out. lvm2 starts neither. With both tables loaded read-only from the stored image, Linux 7.3 returns every byte that was written (`catalog/lvm/direct-tables.tsv`).
