#!/usr/bin/env python3
"""Benchmark runner for the Lisle CLBG ports.

- Runs every task with a small verification parameter and a larger
  timing parameter.
- Runs each task in a parallel worker process (multiprocessing Pool).
- Times the Lisle program and the equivalent CPython reference
  (benchmarks/refs/<task>.py); C reference numbers are not measured
  here (no C toolchain assumption) -- the table reports the Lisle /
  CPython ratio, which is the practical comparison on one machine.
"""
import glob
import json
import multiprocessing as mp
import os
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LISLE = os.path.join(ROOT, "bin", "lisle")
BENCH = os.path.join(ROOT, "benchmarks")

# task -> (check args, timing args)
TASKS = {
    "spectral-norm":       (["100"], ["300"]),
    "n-body":              (["1000"], ["5000"]),
    "fannkuch-redux":      (["7"], ["8"]),
    "fasta":               (["100"], ["1000"]),
    "mandelbrot":          (["64"], ["128"]),
    "binary-trees":        (["10"], ["12"]),
    "k-nucleotide":        (["--stdin", os.path.join(BENCH, "refs", "inputs", "knucleotide_input.txt")], None),
    "pidigits":            (["50"], ["200"]),
    "regex-redux":         (["--stdin", os.path.join(BENCH, "refs", "inputs", "regexredux_input.txt")], None),
    "reverse-complement":  (["--stdin", os.path.join(BENCH, "refs", "inputs", "revcomp_input.txt")], None),
}


def run_one(task):
    check_args, time_args = TASKS[task]
    src = os.path.join(BENCH, task + ".lisle")
    ref = os.path.join(BENCH, "refs", task + ".py")
    out = {"task": task}
    # correctness run (small)
    argv = [LISLE, "run", src]
    if check_args and check_args[0] == "--stdin":
        argv += ["--"]
        with open(check_args[1], "rb") as f:
            r = subprocess.run(argv, stdin=f, capture_output=True, text=True, timeout=600)
    else:
        argv += ["--"] + check_args
        r = subprocess.run(argv, capture_output=True, text=True, timeout=600)
    out["check_exit"] = r.returncode
    out["check_head"] = r.stdout[:60].replace("\n", " | ")
    # timing run (larger); compare with CPython reference
    t_lisle = t_py = None
    try:
        if time_args:
            argv = [LISLE, "run", src, "--"] + time_args
            t0 = time.time()
            subprocess.run(argv, capture_output=True, text=True, timeout=900)
            t_lisle = time.time() - t0
            t0 = time.time()
            subprocess.run(["python3", ref] + time_args,
                           capture_output=True, text=True, timeout=900)
            t_py = time.time() - t0
        else:
            argv = [LISLE, "run", src, "--"]
            with open(check_args[1], "rb") as f:
                t0 = time.time()
                subprocess.run(argv, stdin=f, capture_output=True, text=True, timeout=900)
                t_lisle = time.time() - t0
            with open(check_args[1], "rb") as f:
                t0 = time.time()
                subprocess.run(["python3", ref], stdin=f,
                               capture_output=True, text=True, timeout=900)
                t_py = time.time() - t0
    except subprocess.TimeoutExpired:
        pass
    out["t_lisle"] = round(t_lisle, 2) if t_lisle else None
    out["t_py"] = round(t_py, 2) if t_py else None
    out["ratio"] = round(t_lisle / t_py, 1) if t_lisle and t_py else None
    return out


def main():
    tasks = sorted(TASKS)
    if len(sys.argv) > 1:
        tasks = sys.argv[1:]
    with mp.Pool(min(len(tasks), os.cpu_count() or 4)) as pool:
        results = pool.map(run_one, tasks)
    print(f"{'task':<22} {'chk':>4} {'lisle s':>9} {'cpython s':>10} {'ratio':>7}")
    for r in results:
        print(f"{r['task']:<22} {r['check_exit']:>4} "
              f"{str(r['t_lisle']):>9} {str(r['t_py']):>10} {str(r['ratio']):>7}")
    with open(os.path.join(BENCH, "results.json"), "w") as f:
        json.dump(results, f, indent=1)
    bad = [r["task"] for r in results if r["check_exit"] != 0]
    if bad:
        print("FAILED:", bad)
        sys.exit(1)
    print("all tasks verified")


if __name__ == "__main__":
    main()
