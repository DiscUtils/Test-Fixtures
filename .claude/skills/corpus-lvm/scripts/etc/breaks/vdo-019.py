# A leaf page of the block map holds the page of a later part of the volume, as after a write that went to the wrong place.
v = ld.Vdo(lv('vg/vpool_vdata'))
def leaf(n):      # the page that holds logical block n * 812
    index, root = divmod(n, v.sb['root_count'])
    slots = []
    for _ in range(4):
        index, s = divmod(index, 812)
        slots.append(s)
    pbn = v.sb['root_origin'] + root
    for s in reversed(slots):
        pbn = v.entry(v.page(pbn), s)[0]
    return pbn
full = [n for n in range(1, 4) if v.lookup(n * 812 + 400)]
assert len(full) > 1, 'two full pages'
a, b = leaf(full[0]), leaf(full[1])
edit('lv:vg/vpool_vdata:+%d=copy:vg/vpool_vdata+%d*4096' % (a * 4096, b * 4096))
