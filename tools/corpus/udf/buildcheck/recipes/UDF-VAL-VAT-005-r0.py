CASE = 'UDF-VAL-VAT-005'; ROUTE = 0
HOST = '$MKUDFFS --media-type=bdr img.img 4096'
CHECKS = [
    ('lvd', 268, 4, 2), ('pmap:0', 0, 1, 1), ('pmap:1', 0, 1, 2), ('pmap:1', 5, 22, b'*UDF Virtual Partition'),
    ('pmap:1', 28, 2, 0x0250),                            # default revision 2.50
    ('pd', 184, 4, 2),                                    # write once
    ('vatfe', 27, 1, 248), ('vat', 0, 2, 152),
    ('vat', 144, 2, 0x0250),                              # minUDFReadRev of the VAT header
    ('lvidiu', 40, 2, lambda i: min(int.from_bytes(i.lvidiu()[40:42], 'little'), 0x0260)),
]
# NOT CHECKED the strategy type: the record states no value
