# exfat-dmg-boot-034

**Facts** (generated from the build log and the tally): a 15 MiB image.

A cut-off image: the file ends at 15 MiB while the boot sectors describe a 16 MiB volume, so the tail of /c.bin and the clusters of the folder /d lie behind the end. Everything else, both boot regions, the FAT, the bitmap and the root, is whole. It shows a reader that pads a short read with zeros or garbage: it hands out bytes that are not on the image and an empty /d, where a right reader reports an error for the tail and for the listing of /d, which it still shows as a folder with its times, and reads the rest.
