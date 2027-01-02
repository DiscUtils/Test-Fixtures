# ntfs-val-boot-001

**Facts** (generated from the build log and the tally): an image.

A volume with 128 KiB clusters, so that the sectors-per-cluster byte is a power of two (0xF8) and not a plain count. It catches a reader that takes the byte as 248 sectors. Of the outside readers, The Sleuth Kit refuses the volume for exactly that and libfsntfs lists only part of it.
