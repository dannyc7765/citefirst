"""Split a passage that contains a table into pieces that can be quoted one by one.

A table is written as one line per row, with cells separated by " | ". If it has
column names, they are on the first line, with a line like "--- | ---" below.
"""

import re
from collections.abc import Sequence
from dataclasses import dataclass

CELL = " | "
_RULE = re.compile(r"---( \| ---)*")


@dataclass(frozen=True)
class Piece:
    text: str  # copied exactly from the passage
    columns: str = ""  # the row of column names, if this is a row below one


def has_table(text: str) -> bool:
    return any(CELL in line for line in text.split("\n"))


def split_pieces(text: str, sentence_end: re.Pattern[str]) -> list[Piece]:
    """One piece per table row, and one per sentence of the other text."""
    pieces: list[Piece] = []
    columns = ""
    for line in text.split("\n"):
        if _RULE.fullmatch(line) and pieces:
            columns = pieces[-1].text
        elif CELL in line:
            pieces.append(Piece(line, columns))
        else:
            columns = ""
            pieces.extend(Piece(part.strip()) for part in sentence_end.split(line) if part.strip())
    return pieces


def repeat_column_names(parts: Sequence[str]) -> list[str]:
    """If a table was cut between rows, put its column names above each later part."""
    result: list[str] = []
    names = ""
    for part in parts:
        lines = part.strip("\n").split("\n")
        continues = names and CELL in lines[0] and not any(map(_RULE.fullmatch, lines[1:2]))
        result.append(f"{names}\n{part}" if continues else part)
        for number, line in enumerate(lines):
            if _RULE.fullmatch(line) and number:
                names = f"{lines[number - 1]}\n{line}"
            elif CELL not in line:
                names = ""
    return result


def quote_pieces(pieces: Sequence[Piece]) -> str:
    """Join pieces into a quote, putting the column names above the rows they name."""
    lines: list[str] = []
    for piece in pieces:
        if piece.columns and piece.columns not in lines:
            lines.append(piece.columns)
        lines.append(piece.text)
    return "\n".join(lines)
