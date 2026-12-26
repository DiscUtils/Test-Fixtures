# Of the two areas the first one names a text with a higher seqno, in which lv0 and lv1 have each other's extents, and the checksum in its slot is wrong, that of the header right.
# The recipe's edit leaves the texts the same, so nothing would tell which of them was read.
swap = lambda t: t.replace('lv0 {', 'lvX {').replace('lv1 {', 'lv0 {').replace('lvX {', 'lv1 {')
at = newer(0, 0, swap)
h = bytearray(stack().pvs[0].mdas[0].raw)
h[56] ^= 1      # the checksum in slot 0
edit('disk:0:+%d=hex:%s' % (at, (struct.pack('<I', ld.lvm_crc(bytes(h[4:]))) + bytes(h[4:])).hex()))
