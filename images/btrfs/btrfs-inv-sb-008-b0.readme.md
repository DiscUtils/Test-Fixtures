# btrfs-inv-sb-008-b0

**Facts** (generated from the build log and the tally): a 128 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. BTRFS-INV-SB-008: super root@80 from backup root -1 @0:8. The mistake it shows: Reads the tree that lies at the address and lists a.txt, which was deleted. Right: refused, the block is of an earlier generation than the super block says.

This does not hold here: Each root pointer of the super block (root with generation and root_level; chunk_root with chunk_root_generation and chunk_root_level) is sector aligned and names a tree block whose logical address, generation and level are the ones recorded. What a careless reader does with it: Reads the tree that lies at the address and lists a.txt, which was deleted. Right: refused, the block is of an earlier generation than the super block says.
