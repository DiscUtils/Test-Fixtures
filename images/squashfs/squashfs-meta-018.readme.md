# squashfs-meta-018

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 1101 inodes, 1 fragment block, an export table.

SQUASHFS-META-018: lookup-table index (fragment, id, export): le64 array pointing at metadata blocks, last block partial.
A reader with the mistake looks for all entries in the first metadata block: the later ones fail.
On this image `export-one-block` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
