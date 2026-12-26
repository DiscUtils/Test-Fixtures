# Of the two areas the second one names a text with a higher seqno, in which lv0 and lv1 have each other's extents, and its header has a wrong checksum.
# The recipe's edit leaves the texts the same, so nothing would tell which of them was read.
swap = lambda t: t.replace('lv0 {', 'lvX {').replace('lv1 {', 'lv0 {').replace('lvX {', 'lv1 {')
at = newer(0, 1, swap)
edit('disk:0:+%d=xor8:1' % at)
