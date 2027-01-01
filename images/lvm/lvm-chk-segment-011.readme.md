# lvm-chk-segment-011

**Facts** (generated from the build log and the tally): a 100 MiB image.

The image of its own for LVM-CHK-SEGMENT-011, kept apart from the shared image that held it before, so that a reader that fails it shows nothing about other cases. The case: adjacent unknown segments are never merged (no merge_segments hook).
