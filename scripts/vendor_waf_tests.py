"""Copy the tests of the installed django-waf, at the tag of its version, into ``waf/``.

Run it with ``make waf-tests`` after the pin of django-waf changes: the tests of django-waf then
run with the tests of this package (``python -m django_slow_bot_visitors.testsuite``), so that a new
version of django-waf is checked together with the code that builds on it.
"""

import shutil
import subprocess
import sys
import tempfile
from importlib.metadata import version
from pathlib import Path

REPOSITORY = "https://github.com/icvoss/django-waf"
WAF = Path(__file__).resolve().parent.parent / "waf"


def main() -> None:
    """Replace ``waf/tests`` and ``waf/LICENSE`` with those of the installed version."""
    tag = f"v{version('django-waf')}"
    with tempfile.TemporaryDirectory() as checkout:
        subprocess.run(
            [
                "git",
                "-c",
                "advice.detachedHead=false",
                "clone",
                "-q",
                "--depth",
                "1",
                "--branch",
                tag,
                REPOSITORY,
                checkout,
            ],
            check=True,
        )
        shutil.rmtree(WAF / "tests", ignore_errors=True)
        shutil.copytree(
            Path(checkout) / "tests",
            WAF / "tests",
            ignore=shutil.ignore_patterns("__pycache__"),
        )
        shutil.copy(Path(checkout) / "LICENSE", WAF / "LICENSE")
    (WAF / "VERSION").write_text(tag.removeprefix("v") + "\n")
    sys.stdout.write(f"waf/tests: the tests of django-waf {tag}\n")


if __name__ == "__main__":
    main()
