# exfat-upcase-fatfs

**Facts** (generated from the build log and the tally): a 64 MiB image.

The up-case table: the table that FatFs writes. What a careless reader does with it: accepts only the recommended table (checksum E619D30Dh) or substitutes a built-in one, so look-ups follow other mappings than the volume's and a name is not found or the volume is refused. With the built-in table the hash of ῳ.txt differs from the stored one, so a reader that pre-checks NameHash does not find the file by either name. The only mappings in which the two tables differ are 1FF3h and 1FFCh. The FatFs image's boot region and root layout differ from mkfs.exfat's; the form (table) is the same.
