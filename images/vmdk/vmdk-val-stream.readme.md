# vmdk-val-stream

**Facts:** files `disk.vmdk` (image, 140288 bytes). It is a disk of 4 MiB with 512-byte sectors: the disk's own content at 0+65536; the disk's own content, which does not compress, at 65536+65536; the disk's own content, which does not compress, at 262144+336; the disk's own content at 2621440+65536; zeros elsewhere.

VMDK-VAL-STREAM-001: The GTE points at a marker of 8 bytes LBA and 4 bytes size; the compressed data starts at byte 12 of the same sector. A reader that starts inflating at the sector start, at byte 16 or at the next sector gets an error or wrong data for every grain.

VMDK-VAL-STREAM-002: The data of a compressed grain is a zlib stream (RFC 1950) with header and Adler-32, although the text names RFC 1951. A reader that follows the text to the letter and inflates raw deflate refuses or garbles every grain.

VMDK-VAL-STREAM-003: Incompressible data: the marker size is above the grain size in bytes and the block takes one sector more than a grain. A reader that bounds the compressed size or its buffer by one grain refuses or cuts a sound grain.

VMDK-VAL-STREAM-011: The size field counts the compressed bytes only; with its 12 header bytes the block spills a few bytes into one more sector. A reader that works out the sectors to read from the size alone reads one too few and cuts the end of the grain.

VMDK-VAL-HEADER-002: Version 3 on a streamOptimized extent. A reader written to the text, which names only versions 1 and 2, refuses every current streamOptimized disk.

VMDK-VAL-HEADER-007: Flag bit 1 clear and rgdOffset 0, one directory only. A reader that requires a redundant directory refuses the disk, or takes sector 0 for one.

VMDK-VAL-HEADER-010: Compressed and marker flags, real gdOffset in the first header, tables in front without markers, no footer. A reader that expects every stream to end in a footer, or its tables to have markers, refuses the disk.

Confirmed by qemu-img, qemu-io, libvmdk. qemu is the writer too. 7zip: refuses (7-Zip reads no stream without a marker before its tables, sound or not). No VMware program has read it.
