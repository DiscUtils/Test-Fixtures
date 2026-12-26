# squashfs-inv-packing-012-b1

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 8192-byte blocks, 3 inodes, an export table.

Break of SQUASHFS-INV-PACKING-012 (A compressed block holds a valid stream for its compressor (gzip, xz, lzo, lz4, zstd); a corrupt stream or decoder error fails the read with -EIO): bytes block:/f:0 78daedd7316e04210c46e13ea7d81b04d606cc4dd282c1f73f4266d2a58a96d745ebfe159f3442f3d7dc660bd1c7673cfebe8ff4eb343d2ae90df6cefa9c600ffd19fa33f43f2fffceb1c7cef3a857d81bec9df502fd02fd02fdf28; set inode:/f block_list[0]=387. the stream is whole and of the right length: only its data and the Adler-32 behind it do not agree.
A reader with the mistake does not hold the data against the checksum at the end of the stream: 1000 wrong bytes in f.
On this image `stream-sum-ignored` (other data) of `wrongreaders.py` differs from Linux.
