# squashfs-comp-016

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, xz, 131072-byte blocks, 43 inodes, 1 fragment block, an export table.

SQUASHFS-COMP-016: xz options block in the OpenWrt extended form (longer than 8 bytes: lc/lp/pb, extra fields); kernel reads only the first 8 bytes (vendor form).
A reader with the mistake wants an xz options block of 8 bytes: refuses the longer one.
On this image `options-eight` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
