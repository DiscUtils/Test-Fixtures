# squashfs-grd-dir-024

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 5 inodes, 1 fragment block, an export table.

Break of SQUASHFS-GRD-DIR-024 (A stored name contains no '/'.): set dirent:/d/-etc +8:1=0x2f. the name becomes /etc.
A reader with the mistake joins the stored name to the folder as a path of its own: a file /etc in the root.
On this image `name-joined` (other data) of `wrongreaders.py` differs from Linux.
