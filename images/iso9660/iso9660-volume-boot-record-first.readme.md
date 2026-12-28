# iso9660-volume-boot-record-first

**Facts** (generated from the build log and the tally): an image.

A boot record of another system at sector 16, and the primary descriptor behind it. What a careless reader does with it: Takes sector 16 for the primary descriptor: refuses the disc for its type, or reads the root record at offset 156 of the boot record, where another system's bytes are the record of the folder SUB: the root then lists A.TXT alone.
