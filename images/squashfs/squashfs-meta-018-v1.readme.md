# squashfs-meta-018-v1

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 4096-byte blocks, 514 inodes, 513 fragment blocks, an export table.

SQUASHFS-META-018: lookup-table index (fragment, id, export): le64 array pointing at metadata blocks, last block partial.
A reader with the mistake looks for all entries in the first metadata block: the later ones fail.
On this image `fragments-one-block` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
