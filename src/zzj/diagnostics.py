"""Text and machine-readable diagnostic rendering."""
import json
import unicodedata

from .errors import ZZJError


def display_width(text: str) -> int:
    return sum(0 if unicodedata.combining(c) else
               2 if unicodedata.east_asian_width(c) in ("W", "F") else 1
               for c in text)


def render_diagnostic(error: ZZJError, format: str = "text") -> str:
    if format == "json":
        return json.dumps({"code": error.category, "message": error.message,
                           "source": error.source, "line": error.line,
                           "column": error.column, "frames": error.frames},
                          ensure_ascii=True)
    lines = [str(error)]
    if error.snapshot is not None:
        source_line = error.snapshot.line_text(error.line)
        prefix = f"  {error.line} | "
        before = source_line[:max(0, error.column - 1)].expandtabs(4)
        lines += [prefix + source_line.expandtabs(4),
                  " " * (len(prefix) + display_width(before)) + "^"]
    if error.frames:
        lines.append("ZZJ call stack (most recent first):")
        for frame in error.frames:
            lines.append(f"  {frame['function']} at {frame['source']}:"
                         f"{frame['line']}:{frame['column']}")
    return "\n".join(lines)
