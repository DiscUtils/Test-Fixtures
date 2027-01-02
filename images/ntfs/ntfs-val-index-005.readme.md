# ntfs-val-index-005

**Facts** (generated from the build log and the tally): a 16 MiB image.

A folder whose index blocks still hold deleted entries behind the used size, some of them whole entries. It catches a reader that walks a block up to its allocated size or searches it for entries, and so lists deleted names or lists names twice. Of the outside readers, The Sleuth Kit lists two of the deleted names; Windows lists none.
