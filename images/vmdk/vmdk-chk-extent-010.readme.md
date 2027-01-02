# vmdk-chk-extent-010

**Facts:** files `disk.vmdk` (image, 512 bytes), `disk-s001.vmdk` (extent, 393216 bytes), `disk-s002.vmdk` (extent, 393216 bytes). It is refused, or read as a disk of 4 GiB with 512-byte sectors: the disk's own content at 2147483648+65536; an error for every sector of 0+2147483648; zeros elsewhere.

VMDK-CHK-EXTENT-010: an extent line with a type word that nobody defines, before a sound extent. skips the line and shows a shorter disk with later data moved down, without an error.

**Two answers are right:** to refuse the disk, or the listing: A reader may open the disk if reads in the range of that line give an error and later data stays at its place..

Confirmed by libvmdk. qemu-img: error-on-access (differs: 2147483648 bytes, not 4294967296; 0+1048576 no error but data; 2146435072+1048576 no error but zeros; 2147483648+65536 error: the data ends). qemu-io: error-on-access (differs: 2147483648 bytes, not 4294967296; 0+1048576 no error but data; 2146435072+1048576 no error but zeros; 2147483648+65536 error: qemu-io: read failed: Input/output error [qemu-io: read failed: Input/output error]). 7zip: not-detected (differs: 0+1048576 no error but data; 2146435072+1048576 no error but zeros). No VMware program has read it.
