# ntfs-val-reparse-010

**Facts** (generated from the build log and the tally): an image.

A folder that holds a junction to itself, made by Windows Server 2025, with one file beside the junction and one behind the folder. A reader that goes through junctions while it lists the tree does not come to an end here. A right one lists the junction once, with its target, and both files once. Opening a path through the junction works on Windows, as often as it is repeated; the build does so.
