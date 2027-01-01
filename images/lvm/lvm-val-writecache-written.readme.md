# lvm-val-writecache-written

**Facts** (generated from the build log and the tally): a 300 MiB image.

The newest data of these volumes is in the cache and not on the origin. A reader that skips the cachevol returns old blocks without any error. One volume has been flushed and one discarded, so an empty cache is covered as well.
