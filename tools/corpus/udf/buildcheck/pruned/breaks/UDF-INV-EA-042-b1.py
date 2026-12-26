ID = 'UDF-INV-EA-042'; ELEMENT = 1
BASE = 'UDF-VAT-030-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='vatfe+200', offset=8, size=4, value=188, old=196),
         dict(at='vatfe+248', offset=0, size=2, value=lambda v: v.num('vatfe+248', 0, 2) - 8, extra="the record's how: the attribute's headerChecksum (bytes 0-47) includes the edited length")]
