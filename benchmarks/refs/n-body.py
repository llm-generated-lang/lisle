#!/usr/bin/env python3
"""n-body — Computer Language Benchmarks Game (reference).

Official algorithm (nbody.c, Mark C. Lewis et al.):

  - the 5 solar-system bodies with the official initial state
    (positions in AU, velocities in AU/year scaled by DAYS_PER_YEAR,
    masses in solar-mass/4*pi^2 units scaled by SOLAR_MASS)
  - offset the sun's momentum so the system's total momentum is zero
  - print the total energy ("%0.9f")
  - advance N steps of dt = 0.01 days with the symplectic integrator:
      for every pair i<j:  dx = p_i - p_j; d2 = dx^2+dy^2+dz^2
                           mag = dt / (d2 * sqrt(d2))
                           v_i -= d * m_j * mag ;  v_j += d * m_i * mag
      then for every body: p += dt * v
  - print the total energy again

Output: two lines, each an energy with 9 decimal digits.

Official test sizes: N=1000 (format check, prints -0.169075164 then
-0.169087605), N=50000000 (performance).  Usage: python3 n-body.py [N]
"""
import math
import sys

PI = 3.141592653589793
SOLAR_MASS = 4 * PI * PI
DAYS_PER_YEAR = 365.24


def bodies():
    return [
        # sun
        {"x": 0.0, "y": 0.0, "z": 0.0,
         "vx": 0.0, "vy": 0.0, "vz": 0.0, "mass": SOLAR_MASS},
        # jupiter
        {"x": 4.84143144246472090e+00, "y": -1.16032004402742839e+00,
         "z": -1.03622044471123109e-01,
         "vx": 1.66007664274403694e-03 * DAYS_PER_YEAR,
         "vy": 7.69901118419740425e-03 * DAYS_PER_YEAR,
         "vz": -6.90460016972063023e-05 * DAYS_PER_YEAR,
         "mass": 9.54791938424326609e-04 * SOLAR_MASS},
        # saturn
        {"x": 8.34336671824457987e+00, "y": 4.12479856412430479e+00,
         "z": -4.03523417114321381e-01,
         "vx": -2.76742510726862411e-03 * DAYS_PER_YEAR,
         "vy": 4.99852801234917238e-03 * DAYS_PER_YEAR,
         "vz": 2.30417297573763929e-05 * DAYS_PER_YEAR,
         "mass": 2.85885980666130812e-04 * SOLAR_MASS},
        # uranus
        {"x": 1.28943695621391310e+01, "y": -1.51111514016986312e+01,
         "z": -2.23307578892655734e-01,
         "vx": 2.96460137564761618e-03 * DAYS_PER_YEAR,
         "vy": 2.37847173959480950e-03 * DAYS_PER_YEAR,
         "vz": -2.96589568540237556e-05 * DAYS_PER_YEAR,
         "mass": 4.36624404335156298e-05 * SOLAR_MASS},
        # neptune
        {"x": 1.53796971148509165e+01, "y": -2.59193146099879641e+01,
         "z": 1.79258772950371181e-01,
         "vx": 2.68067772490389322e-03 * DAYS_PER_YEAR,
         "vy": 1.62824170038242295e-03 * DAYS_PER_YEAR,
         "vz": -9.51592254519715870e-05 * DAYS_PER_YEAR,
         "mass": 5.15138902046611451e-05 * SOLAR_MASS},
    ]


def offset_momentum(bs):
    for b in bs:
        bs[0]["vx"] -= b["vx"] * b["mass"] / SOLAR_MASS
        bs[0]["vy"] -= b["vy"] * b["mass"] / SOLAR_MASS
        bs[0]["vz"] -= b["vz"] * b["mass"] / SOLAR_MASS


def advance(bs, dt):
    n = len(bs)
    for i in range(n - 1):
        bi = bs[i]
        for j in range(i + 1, n):
            bj = bs[j]
            dx = bi["x"] - bj["x"]
            dy = bi["y"] - bj["y"]
            dz = bi["z"] - bj["z"]
            dsquared = dx * dx + dy * dy + dz * dz
            dist = math.sqrt(dsquared)
            mag = dt / (dsquared * dist)
            bm, jm = bi["mass"], bj["mass"]
            bi["vx"] -= dx * jm * mag
            bi["vy"] -= dy * jm * mag
            bi["vz"] -= dz * jm * mag
            bj["vx"] += dx * bm * mag
            bj["vy"] += dy * bm * mag
            bj["vz"] += dz * bm * mag
    for b in bs:
        b["x"] += dt * b["vx"]
        b["y"] += dt * b["vy"]
        b["z"] += dt * b["vz"]


def energy(bs):
    e = 0.0
    n = len(bs)
    for i in range(n):
        b = bs[i]
        e += 0.5 * b["mass"] * (b["vx"] * b["vx"] + b["vy"] * b["vy"]
                                + b["vz"] * b["vz"])
        for j in range(i + 1, n):
            c = bs[j]
            dx = b["x"] - c["x"]
            dy = b["y"] - c["y"]
            dz = b["z"] - c["z"]
            e -= b["mass"] * c["mass"] / math.sqrt(dx * dx + dy * dy + dz * dz)
    return e


def main():
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 1000
    bs = bodies()
    offset_momentum(bs)
    print("%.9f" % energy(bs))
    for _ in range(n):
        advance(bs, 0.01)
    print("%.9f" % energy(bs))


if __name__ == "__main__":
    main()
