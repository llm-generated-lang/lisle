#!/usr/bin/env python3
"""spectral-norm — Computer Language Benchmarks Game (reference).

Official algorithm (spectralnorm.c, Sebastien Loisel):

  A(i, j)          = 1.0 / ((i+j)*(i+j+1)/2 + i+1)      (integer /2)
  AtA_times_u      = A^T (A u)
  power method:    u = ones(N), v = anything
                   repeat 10 times:  v = AtA(u);  u = AtA(v)
  von Neumann eigenvalue = sqrt( <u,v> / <v,v> )

Output: one line, the eigenvalue with 9 decimal digits ("%0.9f").

Official test sizes: N=100 (format check, prints 1.274219991),
N=5500 (performance).  Usage: python3 spectral-norm.py [N]
"""
import math
import sys


def a(i, j):
    return 1.0 / ((i + j) * (i + j + 1) // 2 + i + 1)


def a_times(u):
    n = len(u)
    out = [0.0] * n
    for i in range(n):
        acc = 0.0
        for j in range(n):
            acc += a(i, j) * u[j]
        out[i] = acc
    return out


def at_times(u):
    n = len(u)
    out = [0.0] * n
    for i in range(n):
        acc = 0.0
        for j in range(n):
            acc += a(j, i) * u[j]
        out[i] = acc
    return out


def main():
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 100
    u = [1.0] * n
    v = [0.0] * n
    for _ in range(10):
        v = at_times(a_times(u))
        u = at_times(a_times(v))
    vbv = 0.0
    vv = 0.0
    for i in range(n):
        vbv += u[i] * v[i]
        vv += v[i] * v[i]
    print("%.9f" % math.sqrt(vbv / vv))


if __name__ == "__main__":
    main()
