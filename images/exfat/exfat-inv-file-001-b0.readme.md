# exfat-inv-file-001-b0

**Facts** (generated from the build log and the tally): a 16 MiB image.

This does not hold here: ValidDataLength of a file's Stream Extension is at most its DataLength. What a careless reader does with it: takes ValidDataLength as the readable length and returns 8192 bytes of /b.bin, 4096 B and then another file's 4096 C.
