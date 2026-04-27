from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pandas as pd


class DocumentParseError(RuntimeError):
    pass


@dataclass(frozen=True)
class ParsedChunk:
    text: str
    row_index: int


SUPPORTED_TABLE_SUFFIXES = {".csv", ".xlsx"}


def parse_tabular_file(file_path: str | Path) -> list[ParsedChunk]:
    path = Path(file_path)
    if not path.exists():
        raise DocumentParseError(f"File does not exist: {path}")

    suffix = path.suffix.lower()
    if suffix not in SUPPORTED_TABLE_SUFFIXES:
        raise DocumentParseError(f"Unsupported file type: {suffix}")

    try:
        if suffix == ".csv":
            dataframe = pd.read_csv(path, encoding="utf-8")
        else:
            dataframe = pd.read_excel(path, engine="openpyxl")
    except UnicodeDecodeError as exc:
        raise DocumentParseError("CSV must be UTF-8 encoded") from exc
    except Exception as exc:  # pragma: no cover - delegated to pandas/openpyxl
        raise DocumentParseError(f"Failed to parse table file: {path.name}") from exc

    return dataframe_to_chunks(dataframe)


def dataframe_to_chunks(dataframe: pd.DataFrame) -> list[ParsedChunk]:
    column_pairs = [(column, str(column).strip()) for column in dataframe.columns]
    if not column_pairs:
        raise DocumentParseError("Table must include at least one column")
    normalized_columns = [normalized for _, normalized in column_pairs]
    if any(not column for column in normalized_columns):
        raise DocumentParseError("Table contains empty column names")
    if any(column.startswith("Unnamed:") for column in normalized_columns):
        raise DocumentParseError("Table contains missing column names")

    chunks: list[ParsedChunk] = []
    for row_index, row in dataframe.fillna("").iterrows():
        parts = []
        for original_column, normalized_column in column_pairs:
            value = str(row[original_column]).strip()
            if not value:
                continue
            parts.append(f"{normalized_column}: {value}")

        if not parts:
            continue

        chunks.append(ParsedChunk(text=" | ".join(parts), row_index=int(row_index)))

    return chunks
