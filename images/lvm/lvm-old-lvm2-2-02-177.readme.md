# lvm-old-lvm2-2-02-177

**Facts** (generated from the build log and the tally): a 100 MiB image.

lvm2 2.02.177 starts each metadata text on a 4096-byte boundary; the current release uses 512-byte steps. The group
`mda-202` has only its first text, at offset 4096 of the area. The area of `mda-203` is 60 KiB, so its 20 texts fill it and start over
at offset 4096. A reader that computes the place of the text instead of taking it from the area's header fails here.
