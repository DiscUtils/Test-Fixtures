# vhdx-val-log-027

**Facts:** files `disk.vhdx` (image, 8388608 bytes). It is a disk of 8 MiB with 512-byte sectors: the content of the disk at 0+3145728; the content of the disk at 7340032+1048576; zeros elsewhere.

VHDX-VAL-LOG-027: The current header has a LogVersion other than 0 and a zero LogGuid; everything else is right. A reader that refuses on LogVersion alone refuses a disk whose log it does not need; its user gets no disk.

Read by Windows Server 2025, with the data that was written.
