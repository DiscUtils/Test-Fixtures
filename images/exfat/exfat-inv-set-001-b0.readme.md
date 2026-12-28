# exfat-inv-set-001-b0

**Facts** (generated from the build log and the tally): a 16 MiB image.

This does not hold here: SetChecksum of every File entry is the checksum of all entries of its set, every byte except bytes 2 and 3 of the File entry. What a careless reader does with it: drops /a.bin (or fails the listing) for the wrong SetChecksum, as fsck.exfat does, so /a.bin is missing.
