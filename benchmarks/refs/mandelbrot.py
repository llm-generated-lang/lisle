#!/usr/bin/env python3
"""mandelbrot — Computer Language Benchmarks Game (reference).

Official algorithm (mandelbrot.c, Greg Buchholz):

  N-by-N bitmap of [-1.5-i, 0.5+i]:  Cr = 2.0*x/N - 1.5,
  Ci = 2.0*y/N - 1.0; 50 iterations of
      Zi = 2.0*Zr*Zi + Ci;  Zr = Tr - Ti + Cr;  Tr = Zr*Zr;  Ti = Zi*Zi
  stopping early when Tr+Ti > 4.0 (limit^2); a pixel is set (1) when it
  stays inside the limit.

Output: two modes.
  python3 mandelbrot.py N out.pbm   -> binary P4 file: "P4\n<N> <N>\n"
                                       then ceil(N/8) bytes per row,
                                       MSB first, rows padded with 0.
  python3 mandelbrot.py N           -> ASCII P1 to stdout: "P1\n<N> <N>\n"
                                       then one line of '0'/'1' per row.

Official test sizes: N=200 (format check), N=16000 (performance).
The Lisle program defaults to N=100; so does this reference.
"""
import sys


def in_set(cr, ci):
    zr = zi = tr = ti = 0.0
    for _ in range(50):
        zi = 2.0 * zr * zi + ci
        zr = tr - ti + cr
        tr = zr * zr
        ti = zi * zi
        if tr + ti > 4.0:
            return False
    return True


def rows_bits(n):
    rows = []
    for y in range(n):
        ci = 2.0 * y / n - 1.0
        rows.append([1 if in_set(2.0 * x / n - 1.5, ci) else 0
                     for x in range(n)])
    return rows


def main():
    args = [a for a in sys.argv[1:]]
    n = int(args[0]) if args else 100
    bits = rows_bits(n)
    if len(args) > 1:
        out = bytearray()
        out += ("P4\n%d %d\n" % (n, n)).encode("ascii")
        for row in bits:
            acc = 0
            k = 0
            for b in row:
                acc = (acc << 1) | b
                k += 1
                if k == 8:
                    out.append(acc)
                    acc = 0
                    k = 0
            if k:
                out.append(acc << (8 - k))
        with open(args[1], "wb") as f:
            f.write(out)
    else:
        lines = ["P1", "%d %d" % (n, n)]
        for row in bits:
            lines.append("".join(str(b) for b in row))
        sys.stdout.write("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
