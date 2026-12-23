"""Run the project's offline unittest suites and the two pinned scholarly suites."""

import argparse
import os
import re
import subprocess
import sys
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCHOLARLY = ("verifying-bibliography", "surveying-literature")


def run_skill(skill):
    """Run an upstream suite with the one Windows-incompatible assertion skipped."""
    directory = ROOT / ".claude" / "skills" / skill / "assets" / "tests"
    os.chdir(directory)
    suite = unittest.defaultTestLoader.discover(str(directory))
    if os.name == "nt" and skill == "surveying-literature":
        from test_main_tex import TestMainTex

        TestMainTex.test_absolute_main_is_kept = unittest.skip(
            "expects POSIX absolute-path syntax; Windows resolves the path with a drive letter"
        )(TestMainTex.test_absolute_main_is_kept)
    return 0 if unittest.TextTestRunner(verbosity=2).run(suite).wasSuccessful() else 1


def run_suite(name, command, environment):
    started = time.monotonic()
    result = subprocess.run(
        command, cwd=ROOT, env=environment, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        encoding="utf-8", errors="replace",
    )
    return name, result.returncode, result.stdout, time.monotonic() - started


def main(argv=None):
    """Run each suite in its own process to isolate fixture state, several at a time."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--skill", choices=SCHOLARLY)
    parser.add_argument("--jobs", type=int, default=min(4, os.cpu_count() or 1), help="suites at once (default %(default)s)")
    parser.add_argument("-v", "--verbose", action="store_true", help="print every suite's output, not only the failures'")
    args = parser.parse_args(argv)
    if args.skill:
        return run_skill(args.skill)

    environment = {
        **os.environ,
        "PYTHONUTF8": "1",
        "OPENBLAS_NUM_THREADS": "1",
        "SLUGSHOT_TEST_SKIP_MEDIA": "1",
    }
    # Slowest first (the scholarly pair, then the biggest files), so a long suite doesn't start last and run alone.
    suites = [(skill, [sys.executable, __file__, "--skill", skill]) for skill in SCHOLARLY] + [
        (f"tests.{path.stem}", [sys.executable, "-m", "unittest", "-v", f"tests.{path.stem}"])
        for path in sorted((ROOT / "tests").glob("test_*.py"), key=lambda p: -p.stat().st_size)
    ]
    failed, total = [], 0
    with ThreadPoolExecutor(max(1, args.jobs)) as pool:
        for name, code, output, seconds in pool.map(lambda suite: run_suite(*suite, environment), suites):
            ran = re.search(r"^Ran (\d+) tests?", output, re.M)
            count = int(ran.group(1)) if ran else 0
            total += count
            # A suite that ran nothing is a failure too: an import error must not read as a pass.
            ok = code == 0 and count > 0
            if not ok:
                failed.append(name)
            if args.verbose or not ok:
                print(output, flush=True)
            print(f"{'ok  ' if ok else 'FAIL'} {name}: {count} tests, {seconds:.1f}s", flush=True)
    print(f"\n{total} tests in {len(suites)} suites" + (f"; FAILED: {', '.join(failed)}" if failed else ": all passed"))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
