#!/usr/bin/env python3
"""fasta — Computer Language Benchmarks Game (reference).

Official algorithm (fasta description / reference C):

  - repeat the ALU sequence cyclically  (ONE,   2*N characters)
  - weighted random selection from the IUB alphabet        (TWO,   3*N)
  - weighted random selection from the Homo sapiens table  (THREE, 5*N)

  LCG:   IM = 139968, IA = 3877, IC = 29573, Seed = 42
         Seed = (Seed * IA + IC) mod IM
         Random(Max) = Max * Seed / IM
  One shared seed across both random sequences; each nucleotide is
  selected by linear search: the first character whose cumulative
  probability exceeds the random number.

Output: FASTA — a ">TITLE" line, then the sequence wrapped at 60
characters per line.

Official test sizes: N=1000 (format check), N=25000000 (performance).
The Lisle program defaults to N=100; so does this reference.
Usage: python3 fasta.py [N]
"""
import sys

IM = 139968
IA = 3877
IC = 29573

ALU = ("GGCCGGGCGCGGTGGCTCACGCCTGTAATCCCAGCACTTTG"
       "GGAGGCCGAGGCGGGCGGATCACCTGAGGTCAGGAGTTCGA"
       "GACCAGCCTGGCCAACATGGTGAAACCCCGTCTCTACTAAA"
       "AATACAAAAATTAGCCGGGCGTGGTGGCGCGCGCCTGTAAT"
       "CCCAGCTACTCGGGAGGCTGAGGCAGGAGAATCGCTTGAAC"
       "CCGGGAGGCGGAGGTTGCAGTGAGCCGAGATCGCGCCACTG"
       "CACTCCAGCCTGGGCGACAGAGCGAGACTCCGTCTCAAAAA")

IUB = [("a", 0.27), ("c", 0.12), ("g", 0.12), ("t", 0.27),
       ("B", 0.02), ("D", 0.02), ("H", 0.02), ("K", 0.02),
       ("M", 0.02), ("N", 0.02), ("R", 0.02), ("S", 0.02),
       ("V", 0.02), ("W", 0.02), ("Y", 0.02)]

HOMO = [("a", 0.3029549426680), ("c", 0.1979883004921),
        ("g", 0.1975473066391), ("t", 0.3015094502008)]


def cumulative(table):
    out = []
    p = 0.0
    for ch, prob in table:
        p += prob
        out.append((ch, p))
    return out


def repeat_fasta(alu, n, lines):
    alulen = len(alu)
    produced = 0
    while produced < n:
        width = min(60, n - produced)
        start = produced % alulen
        piece = (alu + alu)[start:start + width]
        lines.append(piece)
        produced += width


def random_fasta(cum, n, lines, state):
    chars = "".join(c for c, _ in cum)
    line = []
    for pos in range(n):
        state[0] = (state[0] * IA + IC) % IM
        r = 1.0 * state[0] / IM
        idx = len(cum) - 1
        for i, (_, c) in enumerate(cum):
            if c > r:
                idx = i
                break
        line.append(chars[idx])
        if len(line) == 60:
            lines.append("".join(line))
            line = []
    if line:
        lines.append("".join(line))


def main():
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 100
    lines = []
    lines.append(">ONE Homo sapiens alu")
    repeat_fasta(ALU, n * 2, lines)
    state = [42]
    lines.append(">TWO IUB ambiguity codes")
    random_fasta(cumulative(IUB), n * 3, lines, state)
    lines.append(">THREE Homo sapiens frequency")
    random_fasta(cumulative(HOMO), n * 5, lines, state)
    sys.stdout.write("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
