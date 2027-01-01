# lvm-val-text-019

**Facts** (generated from the build log and the tally): a 64 MiB image.

A leniency of the original program, alone on this image: the status list of the PV section pv0 written with a comma before the closing bracket: ["ALLOCATABLE", ]; lvm2 reads it as the list with one word. The case holds that this is valid, because the program that wrote the format accepts it. One edit in the text; checksums recomputed.
