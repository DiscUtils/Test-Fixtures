# vhdx-val-parent-004

**Facts:** files `disk.vhdx` (image, 5242880 bytes), `parent.vhdx` (parent, 6291456 bytes). It is a disk of 8 MiB with 512-byte sectors: the content of the parent at 0+1048576; the content of the parent at 3145728+1048576; the content of the disk at 5242880+65536; zeros elsewhere.

VHDX-VAL-PARENT-004: Keys and values lie in the item in another order than the entries, with gaps between them, and the entries are not sorted. A reader that takes the strings one after another instead of by their offsets pairs a key with another key's value; its user sees a missing or wrong parent.

Read by Windows Server 2025, with the data that was written.
