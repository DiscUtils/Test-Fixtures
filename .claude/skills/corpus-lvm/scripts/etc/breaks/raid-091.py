# Both superblocks call both images failed, and the first image has older bytes in its first 64 KiB: a reader that goes on gets those.
edit('lv:vg/r_rimage_0:+0=old:65536*$SEED*/old/raid-091')
edit('rsb:vg/r_rmeta_0:+24=le64:3')
