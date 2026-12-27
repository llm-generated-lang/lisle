# pidigits.py -- reference for benchmarks/pidigits.lisle.
#
# Gibbons' unbounded spigot algorithm for the digits of pi ("Unbounded
# Spigot Algorithms for the Digits of Pi", Amer. Math. Monthly 113(4),
# 2006 -- the program quoted on p.318 and developed on pages 4-7; the
# algorithm the Benchmarks Game pidigits task points at, with both
# extract(3) and extract(4)):
#
#   g(q,r,t,k,n,l) = if 4*q+r-t < n*t
#     then n : g(10*q, 10*(r-n*t), t, k, (10*(3*q+r)) `div` t - 10*n, l)
#     else g(q*k, (2*q+r)*l, t*l, k+1, (q*(7*k+2)+r*l) `div` (t*l), l+2)
#
# starting from (1,0,1,1,3,3).  All arithmetic is arbitrary-precision
# integer arithmetic; `div` is floor division (as in Haskell and Python).
#
# Output: the digits 10 to a line, each line padded with spaces to width
# 10, followed by "\t:<total digits printed so far>".

import sys


def pi_digits(want):
    digits = []
    q, r, t, k, n, l = 1, 0, 1, 1, 3, 3
    # Bound on spigot steps (emits + consumes).  Each digit needs about
    # log2(10) ~ 3.4 consumes; 40 per digit is a generous fixed bound, the
    # loop stops as soon as `want` digits are out.
    limit = 64 + 40 * want
    steps = 0
    while len(digits) < want and steps < limit:
        steps += 1
        if 4 * q + r - t < n * t:
            digits.append(n)
            q, r, n = 10 * q, 10 * (r - n * t), (10 * (3 * q + r)) // t - 10 * n
        else:
            q, r, t, k, n, l = (q * k, (2 * q + r) * l, t * l, k + 1,
                                (q * (7 * k + 2) + r * l) // (t * l), l + 2)
    return digits


def main():
    args = sys.argv[1:]
    want = int(args[0]) if args else 20
    digits = pi_digits(want)
    out = []
    for i in range(0, len(digits), 10):
        group = "".join(str(d) for d in digits[i:i + 10])
        out.append(group.ljust(10) + "\t:" + str(i + len(group)))
    if out:
        sys.stdout.write("\n".join(out) + "\n")


main()
