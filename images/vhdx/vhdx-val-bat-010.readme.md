# vhdx-val-bat-010

**Facts:** files `disk.vhdx` (image, 6291456 bytes), `parent.vhdx` (parent, 5242880 bytes). It is a disk of 4160 MiB with 512-byte sectors: the content of the disk at 4296015872+4096; the content of the parent at 4296019968+1044480; zeros elsewhere.

VHDX-VAL-BAT-010: Differencing disk whose payload blocks end inside a chunk, with a PARTIALLY_PRESENT block in that chunk; its bitmap entry follows the unused payload entries that fill the chunk. A reader that sizes the BAT as for a dynamic disk, or looks for the bitmap entry right behind the last payload entry, misses the last bitmap and fails or returns wrong sectors in the last chunk.

Read by Windows Server 2025, with the data that was written.
