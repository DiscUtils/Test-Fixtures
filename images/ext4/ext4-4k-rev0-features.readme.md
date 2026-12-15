# ext4-4k-rev0-features

**Facts** (generated from the build log and the tally): a 4 MiB image; ext4 with 4 KiB blocks; features ext_attr, filetype, large_file; no journal.

A revision 0 superblock (made with mke2fs -t ext2 -E revision=0) in which debugfs set ext_attr, filetype and large_file, one bit in each of the three feature words, without raising the revision. The tally holds revision 0 with a feature bit set.
