# lvm-val-text-013

**Facts** (generated from the build log and the tally): a 64 MiB image.

A leniency of the original program: pe_start written as 04000 in octal form; lvm2 reads the leading 0 as octal, so the data area starts at 2048 and the volume reads as in an ordinary image. The case holds that this is valid, because the program that wrote the format accepts it, and a reader that refuses it is wrong about the format. One edit in the text; checksums recomputed.
