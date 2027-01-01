# ntfs-val-srv-security

**Facts** (generated from the build log and the tally): an image.

Holds security descriptors that Windows Server 2025 stored after they were set through its own API: a SID of 15 sub-authorities, audit and label entries, a null and an empty access list, and object, callback and resource attribute entries. Two forms asked for were not stored that way: the free space with a stale entry and the absent access list. The view gives each descriptor with its audit, label and attribute entries.
