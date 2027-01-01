# The first exception names chunk 2048, the first one behind the 8 MiB store, and known bytes stand there on the PV. The recipe's chunk 1048575
# lies past the end of the disk, where no reader could take other bytes for the chunk.
d = lv('vg/snap1')
assert struct.unpack('<4I', d.read(0, 16)) == (0x70416e53, 1, 1, 8) and d.size == 2048 * 4096, 'the store'
old, new = struct.unpack('<2Q', d.read(4096, 16))
assert old == 0 and new, (old, new)
vg = stack().vgs['vg']
seg = vg.lvs['snap1'].segments[-1]
end = ld.areas(seg)[0][0][1] + seg.val('extent_count')
used = max(ld.areas(s)[0][0][1] + s.val('extent_count') for x in vg.lvs.values() for s in x.segments if ld.areas(s)[0] and ld.areas(s)[0][0][0] in vg.pvs)
assert end == used, 'the extent behind the store is in use'
at = vg.pvs['pv0'].val('pe_start') * 512 + end * vg.extent
edit('disk:0:+%d=old:65536*$SEED*/old/snap-014' % at)
edit('lv:vg/snap1:+4104=le64:2048')
