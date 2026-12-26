# fat-32-media-in-fat-differs

**Facts** (generated from the build log and the tally): a 40 MiB image.

FAT[0] does not repeat the media byte, as mkfs.fat before 4.0 left it. What a careless reader does with it: takes the volume only when FAT[0] holds the media byte.
