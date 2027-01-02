# ntfs-val-srv-compressed

**Facts** (generated from the build log and the tally): an image.

For readers of compressed data: units and chunks stored raw, the compression or sparse flag where nothing is compressed, both flags together, and streams of one file that are stored differently. Each stream has to be decoded from its own attribute header; the file attributes do not say it for the other streams. In particular d.bin has one sparse stream, the named one: its standard information carries the sparse bit, yet Windows Server 2025 reports the file without the sparse attribute.
