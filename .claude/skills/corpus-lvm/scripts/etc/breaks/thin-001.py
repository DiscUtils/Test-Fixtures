# The pool's metadata is the one from before the last transaction, as after a lost write. The recipe raises the number in the text of a sound pool.
edit('lv:vg/pool_tmeta:+0=copy:vg/kept+0*%d' % lv('vg/pool_tmeta').size)
