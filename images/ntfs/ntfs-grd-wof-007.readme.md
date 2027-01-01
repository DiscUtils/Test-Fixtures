# ntfs-grd-wof-007

**Facts** (generated from the build log and the tally): an image.

The first chunk offset of /cases/NTFS-WOF-001/subject points far past the compressed stream. A reader that does not bound the offsets reads the first chunk as sound and then reads past the stream. Windows Server 2025 fails the read with error 4448; the view holds that under ntfs:content_through_reparse.
