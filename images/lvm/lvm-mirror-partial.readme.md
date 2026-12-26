# lvm-mirror-partial

**Facts** (generated from the build log and the tally): a 100 MiB image.

A mirror with a disk log where half of the regions were never brought in sync, on a set whose disk with the first leg is blank. Only the regions whose bit is set in the log can be read from the leg that is left; lvm2 starts the volume with --activationmode partial only. A reader that serves the surviving leg as a whole returns old bytes where the driver returns an error.
