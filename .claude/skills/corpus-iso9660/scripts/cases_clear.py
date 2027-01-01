"""Valid forms that no writer makes and that every reader has one way to go on with: the edit of the case's record on a fresh disc, one image for each."""
import records
from records import MIXED, PLAIN, RR, edits, files, named, seq, two

J = [*PLAIN, "-J"]
A = seq(named("a.txt"), lambda im: (im.do("chmod", "0640", "@/a.txt"), im.do("chown", "1000:100", "@/a.txt")))
# case -> (writer, what fills the tree)
CLEAR = {
    "ISO9660-VAL-DIR-024": (PLAIN, two),
    "ISO9660-VAL-DIR-025": (PLAIN, two),
    "ISO9660-VAL-DIR-026": (PLAIN, two),
    "ISO9660-VAL-DIR-018": (PLAIN, lambda im: (im.w("/A.TXT", 100), im.dir("/EMPTY"))),
    "ISO9660-VAL-INTERLEAVE-001": (PLAIN, files(A_DAT=10240)),
    "ISO9660-VAL-INTERLEAVE-004": (PLAIN, files(A_DAT=10240, B_DAT=2048, C_DAT=10240)),
    "ISO9660-VAL-JOLIET-016": (J, files(A_TXT=6, DIR__B_TXT=5)),
    "ISO9660-VAL-JOLIET-017": (J, named("Read Me - Long Mixed Case Name.Text", "Sub Directory/another_File.bin")),
    "ISO9660-VAL-RRATTR-028": (RR, A),
    "ISO9660-VAL-RRATTR-029": (RR, A),
    "ISO9660-VAL-RRNAME-012": (RR, named(MIXED)),
    "ISO9660-VAL-TIME-008": (PLAIN, files(FILE_TXT=8)),
}
# the editor's own words where the record gives bytes
WORDS = {"ISO9660-VAL-RRATTR-028": ["use", "/a.txt", "PX", "TF", "NM", "PX:8081000000008180010000000000000100000000000000000000000000000000"]}
ACCEPTED = {"ISO9660-VAL-RRATTR-028": ("/a.txt", "the tool that makes the dump takes the first PX entry; Linux, by its code, applies each and keeps the last")}


def images(dl):
    for cid, (fmt, fill) in CLEAR.items():
        r = records.load()[cid]
        im = dl.Image(cid.lower(), fmt, purpose=r["scenario"])
        with im.case(cid, r["mistake"], root=True):
            fill(im)
            im.ed(*WORDS.get(cid) or edits(records.routes(r)[0]))
        if cid in ACCEPTED:
            im.accepted.append(ACCEPTED[cid])
