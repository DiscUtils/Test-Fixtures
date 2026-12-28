# exfat-inv-boot-010-b0

**Facts** (generated from the build log and the tally): a 16 MiB image.

This does not hold here: The major revision (byte 105, the high byte of FileSystemRevision) is 1. What a careless reader does with it: never reads the revision (as the reference reader does): mounts and lists a volume of a layout it does not know.
