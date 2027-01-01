# ntfs-val-nt4-base

**Facts** (generated from the build log and the tally): an image.

The plain NTFS 1.2 volume as NT 4.0 formats and writes it, for readers that assume the 3.x layout: the older record header, the short standard information, no security file or extend folder and a larger attribute definition table. The writing Windows' own listing of the volume confirms the job's 214 files and folders and version 1.2. The view here is Windows Server 2025's listing after its upgrade of the volume to 3.1, so it says nothing of the version, the system files or where the descriptors lie; it agrees with the job. `expect` gives the stored form's values (version 1.2, log 1.1, not dirty) and leaves out what the server cannot give.
