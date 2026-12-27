# binary-trees.py -- reference for benchmarks/binary-trees.lisle.
#
# The official (item-based) binary-trees algorithm:
#   make(item, depth): children hold 2*item-1 (left) and 2*item (right)
#   check: item + check(left) - check(right)
#   stretch tree of depth maxDepth+1 (item 0), then for depth 4..maxDepth
#   step 2, 2^(maxDepth-depth+4) trees with items +i and -i each, then the
#   long-lived tree of depth maxDepth (item 0).
#
# Like the Lisle program, trees are ARRAY-ENCODED: a perfect tree of depth d
# is a flat list of 2^(d+1)-1 node values in level order; the children of the
# node holding v are 2*v-1 and 2*v.  The check is a fold over that array,
# pairing each node value with its sign: the sign of the node at level-k
# position j is (-1)^popcount(j) (+ for left edges, - for right edges),
# precomputed once per depth as a parallel sign table.

import sys


def tree_values(item, depth):
    level = [item]
    flat = [item]
    for _ in range(depth):
        nxt = []
        for v in level:
            nxt.append(2 * v - 1)
            nxt.append(2 * v)
        level = nxt
        flat = flat + level
    return flat


def sign_table(depth):
    level = [1]
    flat = [1]
    for _ in range(depth):
        nxt = []
        for s in level:
            nxt.append(s)
            nxt.append(-s)
        level = nxt
        flat = flat + level
    return flat


def tree_check(item, depth, signs):
    return sum(v * s for v, s in zip(tree_values(item, depth), signs))


def main():
    args = sys.argv[1:]
    n = int(args[0]) if args else 10
    min_depth = 4
    max_depth = max(min_depth + 2, n)
    stretch_depth = max_depth + 1

    out = []
    out.append("stretch tree of depth %d\t check: %d" % (
        stretch_depth, tree_check(0, stretch_depth, sign_table(stretch_depth))))

    for d in range(min_depth, max_depth + 1):
        if d % 2:
            continue
        iterations = 2 ** (max_depth - d + min_depth)
        signs = sign_table(d)
        total = 0
        for i in range(1, iterations + 1):
            total += tree_check(i, d, signs) + tree_check(-i, d, signs)
        out.append("%d\t trees of depth %d\t check: %d" % (iterations * 2, d, total))

    out.append("long lived tree of depth %d\t check: %d" % (
        max_depth, tree_check(0, max_depth, sign_table(max_depth))))

    sys.stdout.write("\n".join(out) + "\n")


main()
