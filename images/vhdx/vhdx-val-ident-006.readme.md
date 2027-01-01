# vhdx-val-ident-006

**Facts:** files `disk.vhdx` (image, 6291456 bytes). It is a disk of 8 MiB with 512-byte sectors: the content of the disk at 0+1048576; given bytes at 7340032+1048576; zeros elsewhere.

VHDX-VAL-IDENT-006: The last 512 bytes of the file belong to a payload block and hold a valid VHD footer (a VHD stored at the end of the virtual disk). A reader that looks for a VHD footer before it looks at the identifier opens the file as a VHD and shows a wrong size and wrong data.

Read by Windows Server 2025, with the data that was written.
