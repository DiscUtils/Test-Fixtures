# fat-val-16-names-cp932

**Facts** (generated from the build log and the tally): a 16 MiB image.

Short names with bytes above 0x7F, read with code page 932. What a careless reader does with it: reads short names with code page 437; takes each byte of a double-byte code page for a character; reads code page 932 with a plain Shift_JIS table, without the NEC and IBM characters; decodes the 11 name bytes in one piece, so that a lead byte at the end of the name takes the extension's first byte; does not look at the case bits; takes each byte of a double-byte code page for a character; lowers the stored bytes A to Z of a short name before the code page decodes them.
