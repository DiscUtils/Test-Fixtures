# Segment 1 of lv0 is not closed, so segment 2 stands inside it. The recipe leaves out the brace that closes the group, after which nothing is lost.
import re
t = stack().vgs['vg'].source['raw'].decode()
m = re.search(r'\]\n\s*\}\n\s*segment2 \{', t)
assert m and t.count('segment2 {') == 1, 'two segments'
esc = lambda s: s.replace('\n', '\\n').replace('\t', '\\t')
edit('text:vg/: ' + esc(m[0]) + ' => ' + esc(m[0].replace('}', '', 1)))
