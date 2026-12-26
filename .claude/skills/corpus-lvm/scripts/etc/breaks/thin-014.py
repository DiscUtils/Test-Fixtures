# The first two mappings of thin1 are exchanged, with the checksum of before. The recipe spoils the checksum of a sound leaf.
m = ld.ThinMeta(lv('vg/pool_tmeta'))
root = m.tops()[1]
b = m.block(root)
flags, count, most = struct.unpack_from('<I', b, 4)[0], *struct.unpack_from('<II', b, 16)
assert flags & 2 and count > 1, 'one leaf'
x, y = b[32 + 8 * most:40 + 8 * most], b[40 + 8 * most:48 + 8 * most]
edit('lv:vg/pool_tmeta:+%d=hex:%s' % (root * 4096 + 32 + 8 * most, (y + x).hex()))
