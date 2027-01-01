# vhdx-val-parent-018

**Facts:** files `disk.vhdx` (image, 5242880 bytes), `parent.vhdx` (parent, 6291456 bytes). It is a disk of 8 MiB with 512-byte sectors: the content of the parent at 0+1048576; the content of the parent at 3145728+1048576; the content of the disk at 5242880+65536; zeros elsewhere.

VHDX-VAL-PARENT-018: The parent locator has the key relative_path twice; the first value leads to the parent and the second to a file that is not there. A reader that lets a later value replace the earlier one reports the parent as missing.

Read by Windows Server 2025, with the data that was written.
