# exfat-upcase-reserved-set

**Facts** (generated from the build log and the tally): a 64 MiB image.

The up-case entry's reserved bytes are not zero. What a careless reader does with it: reads the entry with a generic primary layout (byte 1 as SecondaryCount or flags) and skips following entries: files or the label vanish from the listing, or the entry is rejected and names are folded by a built-in table. exfat-spec Table 23 reserves both ranges; rules.md section 7 allows other bytes there.
