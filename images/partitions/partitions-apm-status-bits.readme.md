# partitions-apm-status-bits

**Facts** (generated from the build log and the tally): a 64 MiB image.

Status word with attribute bits set (valid, allocated, in use, bootable, readable, writable) differing between two partitions, and bits set beyond the low byte (for example 0x100, 0x200, 0x40000000). What a careless reader does with it: reads the status as one byte or little-endian, or masks to the documented bits: entry 2 comes out as 0x7f (low byte or masked), 0x40 (first byte) or 0x7f030040 (little-endian) in place of 0x4000037f.

The right list was read from this disk by Linux and by libblkid, grub, 7zip, sleuthkit, disktype, file.
