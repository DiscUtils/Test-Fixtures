# lvm-val-text-018

**Facts** (generated from the build log and the tally): a 64 MiB image.

A leniency of the original program, alone on this image: pe_start written as +2048 with a leading plus sign; lvm2 reads it as the number 2048 (strtoll takes the sign). The case holds that this is valid, because the program that wrote the format accepts it. One edit in the text; checksums recomputed.
