# squashfs-inv-directory-008

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 5 inodes, 1 fragment block, an export table.

Break of SQUASHFS-INV-DIRECTORY-008 (A stored name contains no '/'.): set dirent:/d/-etc +8:1=0x2f. the name becomes /etc.
The format has no rule for such a name, so the right answer is the folder with all three files, one of them named /etc.
A reader with the mistake fails the folder for the slash, as Linux does, or drops the name.
