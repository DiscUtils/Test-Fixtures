# vmdk-chk-stream-007

**Facts:** files `disk.vmdk` (image, 74240 bytes). It is a disk of 192 KiB with 512-byte sectors: the disk's own content at 0+65536; the disk's own content at 131072+65536; zeros elsewhere.

VMDK-CHK-STREAM-007: A metadata marker (size 0) with an unassigned type above 4 and one sector of payload between the grains. A reader that walks the stream does not notice the unknown type, takes the payload for a grain and loses its place.

**Two answers are right:** the listing, or to refuse the disk: a reader that walks the markers and does not know type 5 may stop with an error at the marker.

Confirmed by qemu-img, qemu-io, libvmdk. qemu is the writer too. 7zip: refuses (7-Zip reads no stream without a marker before its tables, sound or not). No VMware program has read it.
