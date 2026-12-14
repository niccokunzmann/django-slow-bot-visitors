"""Run the tests of this package and of the django-waf it pins.

Run: ``python -m django_slow_bot_visitors.testsuite``.

A site that uses the package runs this from its own tests, so that its environment (the versions
of Django, django-waf, Redis's client, ...) is checked by every test of the protection, offline.
Three suites run, each in its own process, as each has its own settings of Django:

1. the tests of this package;
2. the tests of django-waf, as django-waf runs them;
3. the tests of django-waf with this package as a site uses it (its middleware and its app).

The suites run at the same time, those of django-waf in processes of pytest-xdist; each shows its
output when it ends. ``SLOW_BOT_VISITORS_TEST_WORKERS`` sets the processes of each suite of
django-waf (``0``: none). The tests need the extra ``test``: ``django-slow-bot-visitors[test]``.
Without Celery, as sites run, the tasks of django-waf are tested with its stand-in
(:mod:`~django_slow_bot_visitors.celery_stand_in`).
"""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from importlib.metadata import version
from pathlib import Path

HERE = Path(__file__).resolve().parent
# in the wheel, the tests lie beside the package; in the repository, at its root
SHIPPED = HERE / "testsuite_files"
FILES = SHIPPED if SHIPPED.is_dir() else HERE.parent.parent
OWN = FILES / "django_slow_bot_visitors" if SHIPPED.is_dir() else FILES
WAF = FILES / ("django_waf" if SHIPPED.is_dir() else "waf")


class VersionMismatch(Exception):
    """The tests of django-waf are of another version than the django-waf installed.

    Resolve:
        When the pin of django-waf changed, run ``make waf-tests`` in django-slow-bot-visitors
        and release it.
    """


@dataclass(frozen=True)
class Suite:
    """A run of pytest in a directory, with the settings of Django of its tests.

    Attributes:
        name: What people read.
        directory: Where ``tests/`` lies.
        settings: The module of the settings, such as ``tests.settings``.
        parallel: Whether its tests run in processes of pytest-xdist, worth it for many tests.
        doctests: A package whose examples in docstrings are tested, too.
    """

    name: str
    directory: Path
    settings: str
    parallel: bool = False
    doctests: Path | None = None

    def command(self, ini: Path, arguments: list[str]) -> list[str]:
        """The command that runs the suite, without the configuration of the site that runs it.

        Args:
            ini: An empty configuration of pytest.
            arguments: More arguments for pytest, such as ``-x``.

        Returns:
            The command.
        """
        return [
            sys.executable,
            "-m",
            "pytest",
            "-q",
            "-p",
            "no:cacheprovider",
            "-p",
            "pytest_django",
            "-p",
            "django_slow_bot_visitors.celery_stand_in",
            "-c",
            str(ini),
            "--rootdir",
            str(self.directory),
            "--ds",
            self.settings,
            *self.workers(),
            *arguments,
            "tests",
            *self.doctest_arguments(),
        ]

    def workers(self) -> list[str]:
        """The arguments of pytest-xdist: half of the processors, as two such suites run at once.

        Returns:
            Such as ``["-n", "6"]``; none for a suite that is not parallel.
        """
        count = os.environ.get("SLOW_BOT_VISITORS_TEST_WORKERS")
        count = int(count) if count else max(1, (os.cpu_count() or 2) // 2)
        return ["-n", str(count)] if self.parallel and count > 1 else []

    def doctest_arguments(self) -> list[str]:
        """The arguments that test the examples of the package, without the tests it ships.

        Returns:
            None for a suite without doctests.
        """
        if self.doctests is None:
            return []
        return [
            "--doctest-modules",
            str(self.doctests),
            "--ignore",
            str(self.doctests / "testsuite_files" / "django_waf"),
        ]

    def run(self, ini: Path, arguments: list[str]) -> subprocess.CompletedProcess:
        """Run the suite and keep its output.

        Args:
            ini: An empty configuration of pytest.
            arguments: More arguments for pytest.

        Returns:
            The process that ended, with its exit code and output.
        """
        path = [str(self.directory), str(HERE.parent)]
        if "PYTHONPATH" in os.environ:
            path.append(os.environ["PYTHONPATH"])
        environment = {**os.environ, "PYTHONPATH": os.pathsep.join(path)}
        environment.pop("DJANGO_SETTINGS_MODULE", None)
        return subprocess.run(
            self.command(ini, arguments),
            cwd=self.directory,
            env=environment,
            check=False,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
        )


SUITES = (
    Suite("django-slow-bot-visitors", OWN, "tests.settings", doctests=HERE),
    Suite("django-waf", WAF, "tests.settings", parallel=True),
    Suite(
        "django-waf with django-slow-bot-visitors, as a site uses it",
        WAF,
        "django_slow_bot_visitors_settings",
        parallel=True,
    ),
)


def check_version() -> None:
    """Check that the tests of django-waf are those of the installed version.

    Raises:
        VersionMismatch: When they are not.
    """
    tests = (WAF / "VERSION").read_text().strip()
    installed = version("django-waf")
    if tests != installed:
        raise VersionMismatch(
            f"The tests are of django-waf {tests}, but django-waf {installed} is installed."
        )


def main(arguments: list[str]) -> int:
    """Run every suite at the same time, also when one fails, and say which failed.

    Args:
        arguments: More arguments for pytest, such as ``-x``.

    Returns:
        0 when all passed, else 1.
    """
    check_version()
    with tempfile.TemporaryDirectory() as directory:
        ini = Path(directory) / "pytest.ini"
        # no search for manage.py: inside the virtual environment of a site, it would find the
        # site, whose own package tests would hide the tests of the suites
        ini.write_text("[pytest]\ndjango_find_project = false\n")
        with ThreadPoolExecutor(len(SUITES)) as pool:
            runs = list(pool.map(lambda suite: suite.run(ini, arguments), SUITES))
    failed = []
    for suite, run in zip(SUITES, runs, strict=True):
        sys.stdout.write(f"\n=== {suite.name} ===\n{run.stdout}")
        if run.returncode:
            failed.append(suite.name)
    if failed:
        sys.stdout.write("\nFailed: " + "; ".join(failed) + "\n")
        return 1
    sys.stdout.write("\nAll suites passed.\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
