# ntfs-val-data-008

**Facts** (generated from the build log and the tally): a 16 MiB image.

A sparse file that is not compressed but has compression unit field 4, as ntfs-3g marks every sparse file. It catches a reader that takes the unit field, and not the flags, as the sign of compression and so runs LZNT1 over a plain unit that happens to end in a hole. Windows reports the hole in 64 KiB steps, wider than the runs on the disk show.
