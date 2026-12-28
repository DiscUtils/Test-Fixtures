# exfat-inv-name-001-b0

**Facts** (generated from the build log and the tally): a 16 MiB image.

This does not hold here: NameHash of a Stream Extension is the hash of the set's name (its NameLength characters) up-cased with the volume's up-case table. What a careless reader does with it: relies on the hash and cannot open a file that it lists, or opens it without noticing.
