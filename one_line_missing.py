"""Take one line out of pay() and see which tests notice."""

import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
LINE = "it_is_for_this_payment(yes, payment, key)"

RUN_THE_TESTS = """
import json, pathlib, unittest
import needs_a_yes

assert pathlib.Path(needs_a_yes.__file__).resolve().parent == pathlib.Path.cwd().resolve()

def each(suite):
    for item in suite:
        yield from each(item) if isinstance(item, unittest.TestSuite) else [item]

suite = unittest.defaultTestLoader.loadTestsFromName("test_needs_a_yes")
names = [test.id().rsplit(".", 1)[1] for test in each(suite)]
result = unittest.TestResult()
suite.run(result)
broken = result.failures + result.errors
failed = {getattr(test, "test_case", test).id().rsplit(".", 1)[1] for test, _ in broken}
print(json.dumps([len(set(names) - failed), sorted(failed)]))
"""


def without_the_line():
    """The text of needs_a_yes.py with that one line gone."""
    source = (HERE / "needs_a_yes.py").read_text(encoding="utf-8")
    if source.count(f"    {LINE}\n") != 1:
        sys.exit(f"Stopped: expected the line {LINE} exactly once.")
    return source.replace(f"    {LINE}\n", "")


def run_the_tests(folder):
    done = subprocess.run(
        [sys.executable, "-B", "-c", RUN_THE_TESTS],
        cwd=folder,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    if done.returncode != 0:
        sys.exit(f"Stopped: the tests could not run in {folder}\n{done.stderr}")
    return json.loads(done.stdout.splitlines()[-1])


def main():
    changed = without_the_line()
    with tempfile.TemporaryDirectory() as folder:
        Path(folder, "needs_a_yes.py").write_text(changed, encoding="utf-8")
        shutil.copy(HERE / "test_needs_a_yes.py", folder)
        results = {"With the line": run_the_tests(HERE), "Without the line": run_the_tests(folder)}
    for title, (passed, failed) in results.items():
        print(f"{title}: {passed} of {passed + len(failed)} tests pass, {len(failed)} fail.")
        for name in failed:
            print(f"  {name}")
    noticed = results["Without the line"][1] and not results["With the line"][1]
    return 0 if noticed else 1


if __name__ == "__main__":
    sys.exit(main())
