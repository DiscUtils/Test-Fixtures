# lvm-val-text-020

**Facts** (generated from the build log and the tally): a 64 MiB image.

A leniency of the original program, alone on this image: the status list of the PV section pv0 has a # comment before its closing bracket; lvm2 skips the comment inside the list. The case holds that this is valid, because the program that wrote the format accepts it. One edit in the text; checksums recomputed.
