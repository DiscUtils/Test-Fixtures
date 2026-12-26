# Segment 1 of lv0 is not in the text, so its first segment begins at extent 1. The recipe moves the only segment, whose bytes stay the same.
t = stack().vgs['vg'].source['raw'].decode()
lv0 = t[t.index('lv0 {'):t.index('lv1 {')] if t.index('lv0 {') < t.index('lv1 {') else t[t.index('lv0 {'):]
seg = lv0[lv0.index('segment1 {'):lv0.index('segment2 {')]
esc = lambda s: s.replace('\n', '\\n').replace('\t', '\\t')
edit('text:vg/logical_volumes/lv0: segment_count = 2 => segment_count = 1')
edit('text:vg/logical_volumes/lv0: ' + esc(seg) + ' => \\t')
edit('text:vg/logical_volumes/lv0: segment2 { => segment1 {')
