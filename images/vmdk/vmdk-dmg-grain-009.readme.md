# vmdk-dmg-grain-009

**Facts:** files `disk.vmdk` (image, 163840 bytes). It is a disk of 64 MiB with 512-byte sectors: the disk's own content at 0+98304; an error for every sector of 98304+163840; zeros elsewhere.

VMDK-DMG-GRAIN-009: A copy that ended early behind the tables: one grain cut across the end, later ones wholly past it. A reader that fills the short read with zeros returns false data without a word instead of an error for those grains.

**Two answers are right:** the listing, or: a reader that reads in whole grains may also fail the range from 64 KiB to 96 KiB; if it returns those bytes they are the content that was written.

Confirmed by libvmdk, 7zip. qemu-img: not-detected (differs: 98304+163840 no error but zeros). qemu-io: not-detected (differs: 98304+163840 no error but zeros). No VMware program has read it.
