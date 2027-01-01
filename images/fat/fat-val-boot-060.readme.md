# fat-val-boot-060

**Facts** (generated from the build log and the tally): a 40 MiB image.

FAT32 with 2 reserved sectors, as mkfs.fat -R 2 makes it: no backup boot sector and the first FAT at sector 2. A reader that asks for a backup at sector 6 refuses it, and one that takes 32 reserved sectors for granted finds no FAT.
