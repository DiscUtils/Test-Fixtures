# vhdx-val-header-002

**Facts:** files `disk.vhdx` (image, 6291456 bytes). It is a disk of 8 MiB with 512-byte sectors: the content of the disk at 0+1048576; the content of the disk at 2097152+1048576; zeros elsewhere.

VHDX-VAL-HEADER-002: Both headers are byte-identical and carry the same SequenceNumber, as Disk2vhd writes them. A reader that insists on one larger number finds no current header and refuses a sound disk.

Disk2vhd leaves this form; the image is made by an edit. By the letter of ms-vhdx 2.2.2 equal numbers leave no current header and the file is corrupt, so the answer does not rest on the text: Windows, qemu, 7-Zip and libvhdi all read identical copies.

Read by Windows Server 2025, with the data that was written.
