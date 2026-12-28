# exfat-upcase-run-first

**Facts** (generated from the build log and the tally): a 64 MiB image.

The up-case table: the table begins with a run. What a careless reader does with it: assumes the first 128 entries are stored literally (indexes the table bytes directly for ASCII, or expects a first word of 0000h): a lower-case ASCII name looked up in upper case is not found, or the volume is refused. Indexed directly, the table gives 00C0h for 'a'.
