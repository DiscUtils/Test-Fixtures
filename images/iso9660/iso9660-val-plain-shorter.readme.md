# iso9660-val-plain-shorter

**Facts** (generated from the build log and the tally): an image.

A plain disc on which /FILE004/A.DAT and /FILE004/B.DAT name one extent, and B.DAT's record states 1000 bytes where A.DAT's states 3000 (ISO9660-VAL-FILE-004, the 'one shorter' variant). A reader that keys files by extent location gives B.DAT the first name's size or makes it a hard link of A.DAT; each record's own length is right.
