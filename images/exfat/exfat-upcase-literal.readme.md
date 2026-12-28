# exfat-upcase-literal

**Facts** (generated from the build log and the tally): a 64 MiB image.

The up-case table: a table without runs. What a careless reader does with it: takes the final FFFFh as a run marker and reads past the end of the table, or limits the table to the compressed size, so the volume is refused with an error or look-ups of non-ASCII names in another case fail. Linux compares a word with its index before testing for the marker; fsck.exfat accepts up to 131072 bytes.
