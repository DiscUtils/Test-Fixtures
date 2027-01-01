# vhdx-val-log-022

**Facts:** files `disk.vhdx` (image, 4194304 bytes). It is a disk of 8 MiB with 512-byte sectors: zeros everywhere.

**Two answers are right:** the disk reads exactly as the listing, or it is refused with an error (the log waits, and a reader that does not replay logs may refuse the disk; the state from before the replay is wrong).

VHDX-VAL-LOG-022: The file is shorter than the head entry's LastFileOffset (a multiple of 1 MiB) but not shorter than FlushedFileOffset, and a block that the log maps lies in the missing part. A reader that replays the entries but does not grow the file, or its view of it, reads past its end; its user gets a read error for an allocated block.

The file ends at 4 MiB, the head entry's FlushedFileOffset, and the log puts block 0 there. We cut off the block's data, as if it had never reached the file, so it reads as zeros after the file has grown to LastFileOffset, and the whole disk is zeros. The disk catches a reader that replays the log and then fails to read behind the old end. It does not catch a reader that ignores the log, as libvhdi does: block 0 is not allocated before the replay and reads as zeros too.

Read by Windows Server 2025, which replayed the log and gave zeros for the whole disk, as the listing has them.
