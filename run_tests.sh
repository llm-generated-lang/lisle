#!/usr/bin/env bash
# Run the full test suite: language core, examples/goldens, and every
# subproject's suite.
set -euo pipefail
root="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$root"

echo "== lisle core =="
python3 -m pytest tests/ -q

for sub in compiler editor compressor build; do
  if [ -f "subprojects/$sub/run_tests.sh" ]; then
    echo "== subprojects/$sub =="
    (cd "subprojects/$sub" && ./run_tests.sh)
  fi
done

echo "all test suites passed"
