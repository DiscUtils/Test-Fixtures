# ntfs-val-index-008

**Facts** (generated from the build log and the tally): an image.

An NTFS 1.2 volume whose boot sector gives an index block size of 2048 while the folder's index root and blocks keep 4096, for a reader that takes the size from the boot sector. libfsntfs does so and refuses the folder; ntfs-3g and The Sleuth Kit list all 200 names. The view is the server's listing after its upgrade of the volume to 3.1.
