# vhdx-val-parent-009

**Facts:** files `child/disk.vhdx` (image, 5242880 bytes), `base/parent.vhdx` (parent, 5242880 bytes), `child/parent.vhdx` (decoy, 5242880 bytes). It is a disk of 8 MiB with 512-byte sectors: the content of the parent at 0+1048576; the content of the disk at 5242880+65536; zeros elsewhere.

VHDX-VAL-PARENT-009: relative_path with .. and backslashes names a parent in another folder; a file of the same name that is not the parent lies beside the child. A reader that keeps only the file name or does not turn backslashes into its own separator finds no parent, or the file of the same name beside the child; its user sees a refusal or another disk's data.

Read by Windows Server 2025, with the data that was written.
