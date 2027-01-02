# vmdk-dmg-extent-011

**Facts:** files `disk.vmdk` (image, 512 bytes), `disk-s001.vmdk` (extent, 393216 bytes), `disk-s003.vmdk` (extent, 262144 bytes). It is refused, or read as a disk of 5 GiB with 512-byte sectors: the disk's own content at 0+65536; the disk's own content at 4294967296+65536; an error for every sector of 2147483648+2147483648; zeros elsewhere.

Left out: `disk-s002.vmdk` (extent).

VMDK-DMG-EXTENT-011: split disk, the file of a middle extent is absent, descriptor and other extents are whole. fills the range with zeros or drops it and shows wrong data instead of naming the file.

**Two answers are right:** to refuse the disk, or the listing: A reader may open the disk and give an error for the range that fails (guest 2 GiB to 4 GiB, the range of the absent file), reading the rest as the listing says..

Confirmed by qemu-img, qemu-io, libvmdk. qemu is the writer too. 7zip: error-on-access (differs: 2147483648 bytes, not 5368709120; 4294967296+65536 error: the data ends; 4295032832+1048576 error: the data ends; 5367660544+1048576 error: the data ends [ERRORS: Missing volume : disk-s002.vmdk ERROR: Data Error : disk.img]). No VMware program has read it.
