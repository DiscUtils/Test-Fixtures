# A second label, in sector 0, leads to a metadata area of its own in the bootloader area: an older text in which lv0 and lv1 have each other's
# extents. The real label stays in sector 1.
swap = lambda t: t.replace('lv0 {', 'lvX {').replace('lv1 {', 'lv0 {').replace('lvX {', 'lv1 {')
p = stack().pvs[0]
at, room = p.bootloader[0]
newer(0, 0, swap, seqno=-1, area=(at, room))
b = bytearray(p.label['raw'])
old, new = struct.pack('<Q', p.mdas[0].offset), struct.pack('<QQ', at, room)
q = b.index(old + struct.pack('<Q', p.mdas[0].locn_size))
b[q:q + 16] = new
assert b[8:16] == struct.pack('<Q', 1)      # sector_xl stays 1, in sector 0
b[16:20] = struct.pack('<I', ld.lvm_crc(bytes(b[20:])))
edit('disk:0:+0=hex:' + b.hex())
