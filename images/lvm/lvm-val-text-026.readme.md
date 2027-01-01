# lvm-val-text-026

**Facts** (generated from the build log and the tally): a 64 MiB image.

The metadata text of the VG gives format = "LVM2" in capitals, where lvm2 writes "lvm2". lvm2 matches the name without regard to case, and the kernel reader accepts the volume. A parser that compares the name byte for byte rejects it.
