# exfat-boot-revision-1-01

**Facts** (generated from the build log and the tally): a 16 MiB image.

A later minor revision. What a careless reader does with it: compares the whole field with 1.00 and refuses a volume the specification says a reader should mount (3.1.12: any volume with major revision 1). fsck.exfat 1.4.5, relan and FatFs do refuse it; Linux never reads the field. fsck.exfat -y finds the same revision in the backup region and stops with exit 4. No writer writes 1.01.
