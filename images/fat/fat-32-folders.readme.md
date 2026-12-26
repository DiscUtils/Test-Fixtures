# fat-32-folders

**Facts** (generated from the build log and the tally): a 40 MiB image.

Folders on FAT32: the root is a chain too, and the . and .. entries have a high word. What a careless reader does with it: a reader that follows .. must take 0 for the root's chain; an empty file: no reader reads a cluster for it; the times of . and .. are those of the folder's own entry: nothing differs.
