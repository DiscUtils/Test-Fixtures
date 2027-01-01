# fat-dmg-boot-053

**Facts** (generated from the build log and the tally): a 1440 KiB image.

The disk ends inside the volume, between the two clusters of a folder and before the data of a file. What a careless reader does with it: gives zeros for what lies behind the end of the disk, without an error. A right reader refuses the volume, or reads what lies on the disk and gives an error for the rest.
