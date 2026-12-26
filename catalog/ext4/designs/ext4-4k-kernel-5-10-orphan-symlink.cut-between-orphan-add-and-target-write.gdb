set pagination off
set confirm off
# v5.10 ext4_symlink, a target of 60 bytes or more: the new inode goes on the orphan list in the first handle
hbreak ext4_orphan_add if (inode->i_mode & 0170000) == 0120000
continue
# that handle commits when it stops (as the periodic commit would): the orphan entry is in the journal
set var handle->h_sync = 1
delete
# __page_symlink writes the target in the next handle: cut here, before it
hbreak __page_symlink
continue
bt 4
kill
quit
