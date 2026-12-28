# btrfs-inv-csum-009-b0

**Facts** (generated from the build log and the tally): a 128 MiB image.

This does not hold here: No checksum tree entry covers a sector of a data extent that only files with the NODATASUM inode flag reference. What a careless reader does with it: Checks every sector that has an entry and reports an error for data.bin. Right: the inode says that its data has no checksums, and the file reads whole.
