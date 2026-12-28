# fat-32-folders

**Facts** (generated from the build log and the tally): a 40 MiB image.

Folders on FAT32: the root is a chain too, and the . and .. entries have a high word. What a careless reader does with it: an empty file: no reader reads a cluster for it.
