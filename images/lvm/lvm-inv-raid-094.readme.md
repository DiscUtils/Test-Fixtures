# lvm-inv-raid-094

**Facts** (generated from the build log and the tally): a 64 MiB image.

Goes by a data offset that lies past the end of the first image, and reads what follows the image on the disk: other bytes. The driver gets an error there and reads the second image.
