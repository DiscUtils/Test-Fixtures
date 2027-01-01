set pagination off
set confirm off
# v7.3 EXT4_IOC_RESIZE_FS checkpoints the log (jbd2_journal_flush) once the new groups are added: return from it at once, as if
# the power went before it ran. What the resize logged then stays in the log while later steps use the new groups.
hbreak jbd2_journal_flush
continue
return (int)0
delete
continue
quit
