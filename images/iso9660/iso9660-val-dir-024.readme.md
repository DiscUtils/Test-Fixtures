# iso9660-val-dir-024

**Facts** (generated from the build log and the tally): an image.

Some writer left a folder record one byte short of the even length that the standard asks for. Nothing hangs on that byte: the length still says where the next record begins. A reader that rounds the length up, or that turns the record down, loses files that every tool here reads.
