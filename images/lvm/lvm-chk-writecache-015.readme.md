# lvm-chk-writecache-015

**Facts** (generated from the build log and the tally): a 256 MiB image.

Takes a superblock with another magic for one that was never formatted and reads the origin: its first 64 KiB are the older bytes. The driver refuses the volume.
