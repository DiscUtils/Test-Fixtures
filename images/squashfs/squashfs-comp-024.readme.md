# squashfs-comp-024

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, xz, 131072-byte blocks, 43 inodes, 1 fragment block.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. SQUASHFS-COMP-024: squashfs:sb.compression=xz & squashfs:comp.dictionary_bits=3. The mistake it shows: The xz options block holds dictionary size 114688, which is neither 2^n nor 2^n+2^(n+1). A strict reader refuses the volume; one that decodes each xz stream by its own header gives the true files. Wrong: opening the volume and returning other names, sizes or bytes, or only a part of them. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

SQUASHFS-COMP-024: xz options block with dictionary_size 114688 (2^14+2^15+2^16, three consecutive bits), accepted and written by gensquashfs, refused by the kernel with -EIO.
A dictionary size that Linux refuses and the writer writes: a strict reader refuses the volume, a lenient one goes by each stream's own header and gives the true files.
