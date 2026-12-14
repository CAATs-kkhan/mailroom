"""A newsletter issue: Subject and Preview lines at the top, then the body."""

import re
from dataclasses import dataclass
from pathlib import Path

from mailroom.errors import StopError

HEADER_NAMES: tuple[str, ...] = ("Subject", "Preview")
LINK_PATTERN = re.compile(r"\[(?P<text>[^\]]*)\]\((?P<url>[^)\s]*)\)")


@dataclass(frozen=True)
class Header:
    line: int  # line number in the file, counted from 1
    value: str


@dataclass(frozen=True)
class Link:
    line: int
    text: str
    url: str


class Issue:
    """One issue, split once into its headers and body, so no check splits the text again."""

    def __init__(self, text: str, name: str = "issue") -> None:
        self.name = name
        self.lines: list[str] = text.splitlines()
        self.headers: dict[str, Header] = {}
        index = 0
        while index < len(self.lines):
            key, colon, value = self.lines[index].partition(":")
            key = key.strip()
            if not colon or key not in HEADER_NAMES or key in self.headers:
                break
            self.headers[key] = Header(line=index + 1, value=value.strip())
            index += 1
        while index < len(self.lines) and not self.lines[index].strip():
            index += 1
        self.body_start = index + 1  # line number of the first body line

    @classmethod
    def from_file(cls, path: Path) -> "Issue":
        if not path.is_file():
            raise StopError(f"There is no issue file at {path}.")
        return cls(path.read_text(encoding="utf-8"), name=path.stem)

    def __repr__(self) -> str:
        return f"Issue(name={self.name!r}, subject={self.subject!r}, links={len(self.links)})"

    @property
    def subject(self) -> str | None:
        header = self.headers.get("Subject")
        return header.value if header else None

    @property
    def preview(self) -> str | None:
        header = self.headers.get("Preview")
        return header.value if header else None

    @property
    def body_lines(self) -> list[str]:
        return self.lines[self.body_start - 1 :]

    @property
    def body(self) -> str:
        return "\n".join(self.body_lines) + "\n"

    @property
    def links(self) -> list[Link]:
        """Every [text](url) link in the body. {{unsubscribe_url}} is not a link of this kind."""
        found: list[Link] = []
        for offset, line in enumerate(self.body_lines):
            for match in LINK_PATTERN.finditer(line):
                found.append(Link(self.body_start + offset, match["text"], match["url"]))
        return found

    def personalize(self, first_name: str) -> str:
        """The body with the reader's first name where {{first_name}} was. Other placeholders stay."""
        return self.body.replace("{{first_name}}", first_name)
