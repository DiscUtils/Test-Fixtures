# vhd-val-child-sectors

**Facts:** files `disk.vhd` (image, 4284416 bytes), `parent.vhd` (parent, 4210688 bytes). It is a disk of 4 MiB with 512-byte sectors: 1025 stretches of content, the content of the disk and the content of the parent; zeros elsewhere.

VHD-VAL-BITMAP-001: An allocated block of a differencing disk whose sector bitmap has set and clear bits, with different data in child and parent and non-zero parent data under the clear bits. A reader that takes an allocated block as wholly the child's returns the child's bytes where the parent's data belongs, so the user sees wrong data.

VHD-VAL-BITMAP-002: A differencing block whose bitmap bytes are not symmetric, so that the two bit orders name different sectors. A reader that numbers the bits of a byte from the low end takes the wrong sectors from child and parent, so the user sees wrong data within each group of eight sectors.

Read by Windows Server 2025, with the data that was written.
