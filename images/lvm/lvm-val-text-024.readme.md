# lvm-val-text-024

**Facts** (generated from the build log and the tally): a 64 MiB image.

The status of PV pv0 is written as one string (status = "ALLOCATABLE") where lvm2 reads a list. The kernel reader and vgck 2.03.44 accept it. A parser that needs brackets refuses the section or reads no flags.
