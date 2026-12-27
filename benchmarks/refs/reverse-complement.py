# reverse-complement.py -- reference for benchmarks/reverse-complement.lisle.
#
# Official reverse-complement: read FASTA from stdin, keep each header
# line (starting with ">") as-is, and for each sequence section print the
# reverse complement of the concatenated sequence lines, wrapped at 60
# characters.  The complement table covers the IUB codes:
#   A<->T  C<->G  B<->V  D<->H  R<->Y  K<->M  N/S/W map to themselves.

import sys

COMP = {
    "A": "T", "T": "A", "C": "G", "G": "C",
    "B": "V", "V": "B", "D": "H", "H": "D",
    "N": "N", "R": "Y", "Y": "R", "K": "M", "M": "K",
    "S": "S", "W": "W",
}


def main():
    text = sys.stdin.read()
    lines = text.split("\n") if text else []  # splitLines("") == []
    sections = []
    cur = None
    for line in lines:
        if line.startswith(">"):
            if cur is not None:
                sections.append(cur)
            cur = (line, [])
        else:
            if cur is None:
                cur = ("", [])
            cur[1].append(line)
    if cur is not None:
        sections.append(cur)

    out = []
    for header, seqs in sections:
        seq = "".join(seqs)
        rc = "".join(COMP.get(c, c) for c in reversed(seq))
        out.append(header)
        for i in range(0, len(rc), 60):
            out.append(rc[i:i + 60])
    if out:
        sys.stdout.write("\n".join(out) + "\n")


main()
