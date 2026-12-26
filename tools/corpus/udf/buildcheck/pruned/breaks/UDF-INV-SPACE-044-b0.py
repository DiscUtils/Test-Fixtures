ID = 'UDF-INV-SPACE-044'; ELEMENT = 0
BASE = 'UDF-SPACE-026-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='seq:5', offset=64, size=4, value=0),
         dict(at='seq:5', offset=56, size=4, value=lambda v: v.bs),
         dict(at='seq:5', offset=60, size=4, value=8),
         dict(at='lb:1:8', offset=0, size=2, value=263, struct_ok='the block is all zero before the edit: the record makes the entry there'),
         dict(at='lb:1:8', offset=2, size=2, value=3, struct_ok='the block is all zero before the edit: the record makes the entry there'),
         dict(at='lb:1:8', offset=10, size=2, value=24, struct_ok='the block is all zero before the edit: the record makes the entry there'),
         dict(at='lb:1:8', offset=12, size=4, value=8, struct_ok='the block is all zero before the edit: the record makes the entry there'),
         dict(at='lb:1:8', offset=20, size=2, value=4, struct_ok='the block is all zero before the edit: the record makes the entry there'),
         dict(at='lb:1:8', offset=24, size=2, value=1, struct_ok='the block is all zero before the edit: the record makes the entry there'),
         dict(at='lb:1:8', offset=27, size=1, value=1, struct_ok='the block is all zero before the edit: the record makes the entry there'),
         dict(at='lb:1:8', offset=36, size=4, value=0, struct_ok='the block is all zero before the edit: the record makes the entry there', same_ok='the record writes 0 into a zero block')]
