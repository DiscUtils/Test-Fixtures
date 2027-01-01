# lvm-val-text-028

**Facts** (generated from the build log and the tally): a 64 MiB image.

The thin pool's discards setting is written in capitals (discards = "PASSDOWN"). The kernel reader and vgck 2.03.44 accept it. A parser that compares the word case-sensitively refuses a pool that works.
