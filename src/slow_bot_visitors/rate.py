"""How many requests are allowed in a time: ``60/m``, ``5/5s``, ``1000/h``."""

from __future__ import annotations

import re
from dataclasses import dataclass

UNITS = {"s": 1, "m": 60, "h": 3600, "d": 86400}
PATTERN = re.compile(r"^\s*(\d+)\s*/\s*(\d*)\s*([smhd])\s*$")


@dataclass(frozen=True)
class Rate:
    """A number of requests per window of seconds.

    Attributes:
        count: How many requests a window allows.
        seconds: The length of the window.
    """

    count: int
    seconds: int

    @classmethod
    def parse(cls, text: str) -> Rate:
        """Read a rate.

        Args:
            text: Such as ``60/m``, ``5/5s`` (five in five seconds) or ``1000/h``.

        Returns:
            The rate.

        Raises:
            ValueError: The text is no rate.

        Examples:
            >>> Rate.parse("60/m"), Rate.parse("5/5s")
            (Rate(count=60, seconds=60), Rate(count=5, seconds=5))
        """
        found = PATTERN.match(text)
        if not found:
            raise ValueError(f"not a rate: {text!r}, such as 60/m, 5/5s or 1000/h")
        seconds = int(found[2] or 1) * UNITS[found[3]]
        return cls(int(found[1]), seconds)
