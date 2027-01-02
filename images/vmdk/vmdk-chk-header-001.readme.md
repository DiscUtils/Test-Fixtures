# vmdk-chk-header-001

**Facts:** files `disk.vmdk` (image, 196608 bytes). It is refused. It is no disk that opens.

VMDK-CHK-HEADER-001: A file whose first four bytes are not KDMV, COWD or a descriptor, the rest laid out as a sparse extent. A reader that does not test the magic takes the other fields at their offsets and shows garbage as a disk instead of refusing.

Confirmed by qemu-img, qemu-io, libvmdk, 7zip. qemu is the writer too. No VMware program has read it.
