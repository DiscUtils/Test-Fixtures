# squashfs-sb-010

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 5 inodes, an export table.

SQUASHFS-SB-010: flags bit 4 (NO_FRAG, mask 16) set: no fragments: tails stay in full blocks, fragments=0; fragment_table_start is the current write position with mksquashfs/sqfstar (not -1), -1 with gensquashfs/tar2sqfs; SQUASHFS-SB-053: fragments=0 but export table present (and xattr optional): directory_table is bounded by lookup_table[0] because the fragment step is skipped; export index must end at id_table[0].
A reader with the mistake of SQUASHFS-SB-010 expects each tail in a fragment: the end of the file is missing.
On this image `tail-block-lost` (silent zeros) of `wrongreaders.py` differs from Linux.
A reader with the mistake of SQUASHFS-SB-053 takes the sentinel for a place: refuses the volume.
On this image `export-from-zero` (other data) of `wrongreaders.py` differs from Linux.
