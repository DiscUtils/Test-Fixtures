# udf-512-r250-lvd-two-blocks

**Facts** (generated from the build log and the tally): a 4 MiB image; UDF 2.50 (minimum read 2.50, minimum write 2.50, maximum write 2.50) with 512-byte blocks; partition maps type1, metadata, type1 (the file set on the metadata one); a free space bitmap.

A Logical Volume Descriptor of 516 bytes on 512-byte blocks: it takes two blocks, and the third partition map lies across the border. Linux refuses the volume. A right reader takes the descriptor whole, and `subject` then shows the data of the third map's partition; a reader that cuts it at the block shows a line that says so.
