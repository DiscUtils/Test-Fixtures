# The leaf of thin2 stands over that of thin1, whole and with a right checksum, as after a write that went to the wrong place.
m = ld.ThinMeta(lv('vg/pool_tmeta'))
a, b = m.tops()[1], m.tops()[2]
assert all(struct.unpack_from('<I', m.block(x), 4)[0] & 2 for x in (a, b)), 'one leaf each'
edit('lv:vg/pool_tmeta:+%d=copy:vg/pool_tmeta+%d*4096' % (a * 4096, b * 4096))
