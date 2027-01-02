# vhd-val-parent-014

**Facts:** files `disk.vhd` (image, 2183168 bytes), `middle.vhd` (parent, 2183168 bytes), `base.vhd` (parent, 2109440 bytes). It is a disk of 4 MiB with 512-byte sectors: the content of the base at 0+262144; the content of the middle disk at 262144+262144; the content of the disk at 524288+524288; the content of the base at 1048576+1048576; zeros elsewhere.

VHD-VAL-PARENT-014: A differencing disk over a differencing disk over a base, with sectors that live at each of the three levels. A reader that follows one level only returns zeros for the sectors that live in the grandparent.

Read by Windows Server 2025, with the data that was written.
