"""Problems we report, and the one kind of error that stops everything."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Problem:
    """One thing wrong in one row or line. Problems are collected and reported, never raised."""

    where: str  # "row 3" in a CSV file, "line 1" in an issue, "email 4" in a plan
    field: str
    message: str
    who: str = ""

    def __str__(self) -> str:
        who = f" ({self.who})" if self.who else ""
        return f"{self.where}{who}, {self.field}: {self.message}"


class StopError(Exception):
    """A user's mistake that stops everything, such as a missing file.

    The commands print its message as one plain sentence, with no traceback, and exit 2.
    """
