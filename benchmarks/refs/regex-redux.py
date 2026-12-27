# regex-redux.py -- reference for benchmarks/regex-redux.lisle.
#
# Official regex-redux: read FASTA from stdin, record the input length,
# remove FASTA sequence descriptions (lines starting with ">") and all
# linefeeds, count the nine official 8-mer/reverse-complement patterns,
# then apply the five official replacement patterns one at a time in
# order, and print the three lengths.
#
# The patterns and their semantics are exactly the official ones; this
# reference states them with Python's `re` (the ground truth the shootout
# uses).  The Lisle program reproduces the same behaviour with a small
# NFA (literals, [...] classes, | alternation) for the nine count
# patterns and the three fixed-width replacements, plus dedicated scans
# for the two variable-width patterns <[^>]*> and \|[^|][^|]*\|.

import re
import sys

COUNT_PATTERNS = [
    "agggtaaa|tttaccct",
    "[cgt]gggtaaa|tttaccc[acg]",
    "a[act]ggtaaa|tttacc[agt]t",
    "ag[act]gtaaa|tttac[agt]ct",
    "agg[act]taaa|ttta[agt]cct",
    "aggg[acg]aaa|ttt[cgt]ccct",
    "agggt[cgt]aa|tt[acg]accct",
    "agggta[cgt]a|t[acg]taccct",
    "agggtaa[cgt]|[acg]ttaccct",
]

REPLACEMENTS = [
    ("tHa[Nt]", "<4>"),
    ("aND|caN|Ha[DS]|WaS", "<3>"),
    ("a[NSt]|BY", "<2>"),
    ("<[^>]*>", "|"),
    ("\\|[^|][^|]*\\|", "-"),
]


def main():
    text = sys.stdin.read()
    ilen = len(text)
    seq = "".join(line for line in text.split("\n") if not line.startswith(">"))
    clen = len(seq)

    out = []
    for pat in COUNT_PATTERNS:
        out.append("%s %d" % (pat, len(re.findall(pat, seq))))
    out.append("")

    cur = seq
    for pat, repl in REPLACEMENTS:
        cur = re.sub(pat, repl, cur)

    out.append(str(ilen))
    out.append(str(clen))
    out.append(str(len(cur)))
    sys.stdout.write("\n".join(out) + "\n")


main()
