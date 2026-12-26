# fat-16-names-cp936

**Facts** (generated from the build log and the tally): a 16 MiB image.

Short names with bytes above 0x7F, read with code page 936. What a careless reader does with it: reads short names with code page 437; takes each byte of a double-byte code page for a character; reads short names with code page 437.
