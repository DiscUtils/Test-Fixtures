# lvm-dmg-writecache-014

**Facts** (generated from the build log and the tally): a 100 MiB image.

Two forms that today's tools reject: a snapshot with a chunk size outside the range, which takes the whole group down, and a writecache with a watermark on the wrong side of the kernel's default for the other.
