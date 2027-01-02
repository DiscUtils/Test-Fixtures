# vhd-val-parent-016

**Facts:** files `disk.vhd` (image, 2183168 bytes), `parent.vhd` (parent, 4194816 bytes). It is a disk of 4 MiB with 512-byte sectors: the content of the parent at 0+1048576; the content of the disk at 1048576+65536; the content of the parent at 1114112+3080192.

VHD-VAL-PARENT-016: A differencing disk over a fixed parent. A reader that expects a dynamic header and a BAT in every parent refuses the chain, or takes the parent's data for them and shows wrong data.

Read by Windows Server 2025, with the data that was written.
