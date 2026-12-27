# k-nucleotide.py -- reference for benchmarks/k-nucleotide.lisle.
#
# Official k-nucleotide: read FASTA from stdin, take the sequence lines
# following the ">THREE..." header (upper-cased, newlines dropped, stopping
# at the next header), then
#   - print "%s %.3f" percentage frequencies (100*count/total, 3 decimals)
#     of every observed 1-mer and 2-mer, sorted by descending count then
#     ascending sequence, each section followed by a blank line;
#   - print "%d\t%s" counts for the five specific sequences
#     GGT GGTA GGTATT GGTATTTTAATT GGTATTTTAATTTATAGT, in that order.
# Counts are overlapping occurrences: every position i contributes the
# k-mer at i.

import sys

QUERIES = ["GGT", "GGTA", "GGTATT", "GGTATTTTAATT", "GGTATTTTAATTTATAGT"]
BASES = ["A", "C", "G", "T"]


def three_sequence(text):
    mode = 0  # 0 before the THREE header, 1 inside, 2 after
    parts = []
    for line in text.split("\n"):
        if mode == 0:
            if line.startswith(">THREE"):
                mode = 1
        elif mode == 1:
            if line.startswith(">"):
                mode = 2
            else:
                parts.append(line.upper())
    return "".join(parts)


def count_frame(seq, k):
    table = {}
    for i in range(max(0, len(seq) - k + 1)):
        key = seq[i:i + k]
        table[key] = table.get(key, 0) + 1
    return table


def pct_lines(table, candidates):
    items = [[c, table.get(c, 0)] for c in candidates]
    items = [it for it in items if it[1] > 0]
    items.sort(key=lambda p: (-p[1], p[0]))
    total = sum(it[1] for it in items)
    return ["%s %.3f" % (name, 100.0 * cnt / total) for name, cnt in items]


def main():
    text = sys.stdin.read()
    seq = three_sequence(text)

    dinucs = [a + b for a in BASES for b in BASES]

    lines = []
    lines += pct_lines(count_frame(seq, 1), BASES)
    lines.append("")
    lines += pct_lines(count_frame(seq, 2), dinucs)
    lines.append("")
    for q in QUERIES:
        table = count_frame(seq, len(q))
        lines.append("%d\t%s" % (table.get(q, 0), q))

    sys.stdout.write("\n".join(lines) + "\n")


main()
