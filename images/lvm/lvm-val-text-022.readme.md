# lvm-val-text-022

**Facts** (generated from the build log and the tally): a 64 MiB image.

A leniency of the original program, alone on this image: the status list of the VG section written without commas between its words: ["RESIZEABLE" "READ" "WRITE"]; lvm2 reads it as the list of three words. The case holds that this is valid, because the program that wrote the format accepts it. One edit in the text; checksums recomputed.
