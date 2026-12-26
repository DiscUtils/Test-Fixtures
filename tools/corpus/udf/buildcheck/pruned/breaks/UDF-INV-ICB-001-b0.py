ID = 'UDF-INV-ICB-001'; ELEMENT = 0
BASE = 'UDF-ICB-020-r0'; CHECKSUM = 'recompute'
def one_more_hop(v):
    n, hops = v.num('fid:/f', 24), 0
    while v.num('lb:0:%d' % n, 20, 2) == 4096 and hops <= 1100:
        n, hops = v.num('lb:0:%d' % (n + 1), 40), hops + 1
    assert hops == 1024, 'the chain of the base has %d hops' % hops
    assert not any(v.get('lb:0:%d' % (n + 1))) and not any(v.get('lb:0:%d' % (n + 2))), 'no free blocks behind the chain'
    v.copy('lb:0:%d' % n, 'lb:0:%d' % (n + 2))      # X1025 = X1024 + 2
    for e in EDITS:
        e['at'] = 'lb:0:%d' % (n + {'X': 0, 'IE': 1, 'C': 2}[e['at'][5:]])
EDITS = [dict(at='lb:0:X', offset=20, size=2, value=4096, old=4, struct_ok='the base writes an EFE (mkudffs default revision)'),
         dict(at='lb:0:X', offset=12, size=4, value=lambda v: v.lbn(EDITS[0]["at"]), same_ok='the value the block must hold', struct_ok='the base writes an EFE (mkudffs default revision)'),
         dict(at='lb:0:IE', offset=0, size=2, value=259, struct_ok='a blank block before the edits; they make the indirect entry there'),
         dict(at='lb:0:IE', offset=2, size=2, value=3, struct_ok='a blank block before the edits; they make the indirect entry there'),
         dict(at='lb:0:IE', offset=10, size=2, value=36, struct_ok='a blank block before the edits; they make the indirect entry there'),
         dict(at='lb:0:IE', offset=12, size=4, value=lambda v: v.lbn(EDITS[0]["at"]) + 1, struct_ok='a blank block before the edits; they make the indirect entry there'),
         dict(at='lb:0:IE', offset=20, size=2, value=4096, struct_ok='a blank block before the edits; they make the indirect entry there'),
         dict(at='lb:0:IE', offset=36, size=4, value=lambda v: v.bs, struct_ok='a blank block before the edits; they make the indirect entry there'),
         dict(at='lb:0:IE', offset=40, size=4, value=lambda v: v.lbn(EDITS[0]["at"]) + 2, struct_ok='a blank block before the edits; they make the indirect entry there'),
         dict(at='lb:0:IE', offset=44, size=2, value=0, same_ok='the block is blank', struct_ok='a blank block before the edits; they make the indirect entry there'),
         dict(at='lb:0:C', offset=12, size=4, value=lambda v: v.lbn(EDITS[0]["at"]) + 2, struct_ok='the base writes an EFE (mkudffs default revision)')]
PREP = one_more_hop
SUBJECT = '/f'
