# ntfs-val-lnx-special

**Facts** (generated from the build log and the tally): a 16 MiB image.

Files that only Linux writes: device files and a pipe with the attributes of WSL in the small set that ntfs-3g uses, and a file record filled to its last byte, which Windows always avoids.
