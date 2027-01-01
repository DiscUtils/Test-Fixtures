ID = 'UDF-GRD-VAT-022'
BASE = 'UDF-VAL-VAT-001-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='vat', offset=0, size=4, value=lambda v: v.num('pd', 192, 4))]

def PREP(w):      # the entry of the root directory's virtual block; offsets of the record count from the entry
    EDITS[0]['at'] = 'vat+%d' % (w.num('vat', 0, 2) + 4 * w.num('fsd', 404, 4))
