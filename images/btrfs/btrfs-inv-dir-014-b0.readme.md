# btrfs-inv-dir-014-b0

**Facts** (generated from the build log and the tally): a 128 MiB image.

This does not hold here: No two entries of one directory have the same name: not two records of one DIR_ITEM, nor two DIR_INDEX items. What a careless reader does with it: Fails on the name that comes twice while it builds a table of names, and loses the folder. Right: Linux lists the name twice, and both open the first file.
