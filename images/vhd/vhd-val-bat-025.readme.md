# vhd-val-bat-025

**Facts:** files `disk.vhd` (image, 1118208 bytes), `parent.vhd` (parent, 4210688 bytes). It is a disk of 4 MiB with 512-byte sectors: the content of the parent at 0+1048576; the content of the disk at 1048576+65536; the content of the parent at 1114112+2031616; the content of the disk at 3145728+524288; the content of the parent at 3670016+524288.

VHD-VAL-BAT-025: A differencing disk with 512 KiB blocks over a parent with 2 MiB blocks, or the reverse. A reader that looks up the parent with the block number and block size of the child returns the data of another place of the parent.

Read by Windows Server 2025, with the data that was written.
