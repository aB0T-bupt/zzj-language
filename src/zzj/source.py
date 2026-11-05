"""Immutable source snapshots shared by tokens and diagnostics."""
from dataclasses import dataclass


@dataclass(frozen=True)
class SourceSnapshot:
    name: str
    text: str

    def line_text(self, line: int) -> str:
        lines = self.text.split("\n")
        return lines[line - 1].rstrip("\r") if 1 <= line <= len(lines) else ""


class SourceManager:
    def __init__(self) -> None:
        self.sources: list[SourceSnapshot] = []

    def register(self, name: str, text: str) -> SourceSnapshot:
        snapshot = SourceSnapshot(name, text)
        self.sources.append(snapshot)
        return snapshot
