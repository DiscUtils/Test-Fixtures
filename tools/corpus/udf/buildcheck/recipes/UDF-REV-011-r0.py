CASE = 'UDF-REV-011'; ROUTE = 0
HOST = '$MKUDFFS --new-file img.img 4096'
L = b'\x04\x05'        # OS class UNIX, OS id Linux
CHECKS = [
    # implementation identifiers: class at suffix +0, id +1
    ('pvd', 412, 2, L), ('pd', 220, 2, L), ('lvd', 296, 2, L), ('lvidiu', 24, 2, L), ('fe:/', 192, 2, L),
    ('vds:4', 46, 2, L),     # UDF identifier suffix of the IUVD: class +2, id +3
]
