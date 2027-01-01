# iso9660-val-rock-names-cut

**Facts** (generated from the build log and the tally): an image.

A Rock Ridge and Joliet disc with two long Cyrillic names that the writer splits between two NM entries, one of them inside a character (ISO9660-VAL-RRNAME-003), and a root of mode 0751 that only its own '.' record describes (ISO9660-VAL-RRATTR-003). A reader that decodes each NM piece before joining garbles the first name; one that gives the root default attributes shows 0755.
