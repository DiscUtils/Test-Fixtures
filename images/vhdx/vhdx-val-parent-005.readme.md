# vhdx-val-parent-005

**Facts:** files `disk.vhdx` (image, 5242880 bytes), `grund-éà-ЖΩ-𝄞.vhdx` (parent, 5242880 bytes). It is a disk of 8 MiB with 512-byte sectors: the content of the parent at 0+1048576; the content of the disk at 5242880+65536; zeros elsewhere.

VHDX-VAL-PARENT-005: A parent file name with non-ASCII characters and a surrogate pair, stored as UTF-16LE with its length in bytes. A reader that narrows each unit to a byte or takes the length for a count of characters builds another name; its user sees the parent reported missing.

Read by Windows Server 2025, with the data that was written.
