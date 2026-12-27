#!/usr/bin/env python3
"""fannkuch-redux — Computer Language Benchmarks Game (reference).

Official algorithm (see the task description):

  - generate all n! permutations of {1..n} in the standard "prefix
    rotation" order: rotate the first k+1 elements left so that each
    element takes the (k+1)-th position, and for each rotation generate
    the k! permutations of the first k elements (maintained with the
    count[] array of the reference implementations)
  - for each permutation, count the flips: take the first element k,
    reverse the first k+1 elements, repeat until the first element is 1
  - checksum += (permutation index even ? +flips : -flips)
  - track the maximum flip count

Output: two lines —
  <checksum>
  Pfannkuchen(<n>) = <max flips>

Official test sizes: N=7 (format check; prints 228 then
"Pfannkuchen(7) = 16"), N=12 (performance; checksum 287702583? see
below, Pfannkuchen(12) = 65).  Usage: python3 fannkuch-redux.py [N]
"""
import sys


def flips(p, n, bound):
    """Flips needed to sort one permutation (0-based values 0..n-1)."""
    work = list(p)
    f = 0
    k = work[0]
    while k != 0:
        # reverse the first k+1 elements
        work[:k + 1] = work[k::-1]
        f += 1
        k = work[0]
    return f


def main():
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 7
    perm = list(range(n))
    counts = [i + 1 for i in range(n)]  # counts[r] = rotations left at level r
    checksum = 0
    maxflips = 0
    total = 1
    for i in range(2, n + 1):
        total *= i
    for index in range(total):
        f = flips(perm, n, None)
        checksum += f if index % 2 == 0 else -f
        if f > maxflips:
            maxflips = f
        # advance to the next permutation (prefix-rotation order)
        r = 1
        while r < n:
            first = perm[0]
            perm[:r + 1] = perm[1:r + 1] + [first]  # rotate first r+1 left
            counts[r] -= 1
            if counts[r] > 0:
                break
            counts[r] = r + 1
            r += 1
    print(checksum)
    print("Pfannkuchen(%d) = %d" % (n, maxflips))


if __name__ == "__main__":
    main()
