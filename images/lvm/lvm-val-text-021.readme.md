# lvm-val-text-021

**Facts** (generated from the build log and the tally): a 64 MiB image.

A leniency of the original program, alone on this image: pe_start written as pe_start=2048 with no space around the equals sign; lvm2 reads it as the key and its number. The case holds that this is valid, because the program that wrote the format accepts it. One edit in the text; checksums recomputed.
