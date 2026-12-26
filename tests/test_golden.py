"""Golden-output tests for the example programs."""

import os

from conftest import cli, ROOT

EXAMPLES = [
    ("hello.lisle", "hello.txt", [], None),
    ("fizzbuzz.lisle", "fizzbuzz.txt", [], None),
    ("receipt.lisle", "receipt.txt", [], None),
    ("wordcount.lisle", "wordcount.txt", [],
     "the quick brown fox\njumps over\nthe lazy dog\n"),
]


def test_goldens():
    for src_name, golden_name, args, stdin_text in EXAMPLES:
        golden_path = os.path.join(ROOT, "examples", "golden", golden_name)
        with open(golden_path) as f:
            expected = f.read()
        r = cli("run", os.path.join("examples", src_name),
                stdin_text=stdin_text)
        assert r.returncode == 0, "%s failed: %s" % (src_name, r.stderr)
        assert r.stdout == expected, (
            "%s: output drifted from golden %s" % (src_name, golden_name))
