# One cache block instead of all, with the checksum of before: the other cached blocks count as not cached. The recipe spoils the checksum of a sound superblock.
edit('cache:vg/cpool_cpool_cmeta:cache_blocks=le32:1')
