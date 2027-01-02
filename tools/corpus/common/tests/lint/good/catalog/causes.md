# Causes of damage in `t`

A folder is changed block by block, each block before its checksum; the first superblock is written before the second.

| Key | Kind | Cause | Written | Not written | Source |
|---|---|---|---|---|---|
| `rename-half` | a | the driver renames, stopped between two blocks | the block with the new entry | the block with the old entry, the checksum | linux:fs/t/namei.c:70 |
| `second-superblock-old` | d | the driver writes the second superblock only when it unmounts | the first superblock | the second one | linux:fs/t/super.c:60 |
| `image-cut` | c | a copy ended early | everything before the cut | everything behind it | any format |
| `mkt-size-32` | e | mkt 1.2 | the low 32 bits of a size | the high bits | mkt:main.c:90, bug 77 |

Marked by the format, so valid: a volume that was not unmounted (`state` 1).
