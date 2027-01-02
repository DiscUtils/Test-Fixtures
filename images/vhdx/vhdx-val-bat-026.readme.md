# vhdx-val-bat-026

**Facts:** files `disk.vhdx` (image, 73400320 bytes). It is a disk of 16132 GiB with 512-byte sectors: the content of the disk at 17321603039232+65536; zeros elsewhere.

VHDX-VAL-BAT-026: Dynamic disk whose payload block count is a multiple of the chunk ratio and whose BAT region is exactly full, since no bitmap entry follows the last payload entry (64 MiB blocks, 512-byte sectors, 4033 chunks: 262144 entries in 2 MiB). A reader that counts one bitmap entry for every chunk needs one entry more than there is and refuses the disk or reads behind the BAT.

Read by Windows Server 2025, with the data that was written.
