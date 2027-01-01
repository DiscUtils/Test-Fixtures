# lvm-val-headers-written-4

**Facts** (generated from the build log and the tally): a 100 MiB image.

Metadata areas in states that ordinary use leaves behind: emptied by `vgremove`, ignored by the group, wrapped around the end of the ring, and never used on a disk that held other bytes before. Old text stays in all of them, so a reader must follow the header and not search.
