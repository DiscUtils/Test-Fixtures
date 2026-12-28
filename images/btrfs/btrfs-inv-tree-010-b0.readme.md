# btrfs-inv-tree-010-b0

**Facts** (generated from the build log and the tally): a 128 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. BTRFS-INV-TREE-010: root block of tree 5 nritems@96 u32 0. The mistake it shows: Shows a volume without files. Right: refused, this tree has at least its root folder.

This does not hold here: The root block of the root tree, chunk tree, device tree, top file tree (5), data reloc tree and, without extent tree v2, extent tree is not an empty leaf (a relocation block excepted), and no leaf below a node is empty in any tree. What a careless reader does with it: Shows a volume without files. Right: refused, this tree has at least its root folder.
