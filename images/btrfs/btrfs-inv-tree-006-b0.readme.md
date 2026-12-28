# btrfs-inv-tree-006-b0

**Facts** (generated from the build log and the tally): a 128 MiB image.

This does not hold here: A root block named by a root item or the super block has that tree's id as header owner (log and relocation trees excepted); a block below a non-file tree's root has that tree's id, and a block below a file tree's root has the id of a file tree (5, or 256 to -256). What a careless reader does with it: Takes a block that says it is the checksum tree's: a/f20 has other bytes. Right: an error for what lies in the leaf.
