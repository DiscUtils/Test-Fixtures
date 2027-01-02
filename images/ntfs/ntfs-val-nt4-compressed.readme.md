# ntfs-val-nt4-compressed

**Facts** (generated from the build log and the tally): an image.

The compressed files a 1.2 volume holds: NT 4.0 writes them with the same flag, compression unit and holes as later releases, so a reader must not tie compression to version 3.0 or later (ntfs-3g refuses both files here). Each 64 KiB unit is 4096 bytes of a repeated 64-byte block and then zeros, so the chunks need back-references past offset 16; D ends inside its second unit.
