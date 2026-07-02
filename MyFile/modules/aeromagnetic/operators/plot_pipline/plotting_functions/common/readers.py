from __future__ import annotations

from pathlib import Path
from typing import Any, Iterable

import pandas as pd
from charset_normalizer import from_path

from .constants import SUPPORTED_EXTENSIONS


class _ReaderOptionsLike:
    excel_sheet: str | int | None
    encoding: str | None


def iter_input_files(input_path: Path, recursive: bool) -> Iterable[Path]:
    if input_path.is_file() and input_path.suffix.lower() in SUPPORTED_EXTENSIONS:
        yield input_path
        return
    pattern = "**/*" if recursive else "*"
    if input_path.is_dir():
        for path in sorted(input_path.glob(pattern)):
            if path.is_file() and path.suffix.lower() in SUPPORTED_EXTENSIONS:
                yield path


def read_tables(file_path: Path, options: _ReaderOptionsLike) -> Iterable[tuple[pd.DataFrame, dict[str, Any]]]:
    suffix = file_path.suffix.lower()
    if suffix in {".xls", ".xlsx"}:
        excel = pd.ExcelFile(file_path)
        sheets: list[str | int]
        if options.excel_sheet is None:
            sheets = list(excel.sheet_names)
        else:
            sheets = [options.excel_sheet]
        for sheet in sheets:
            frame = pd.read_excel(file_path, sheet_name=sheet, dtype=object)
            frame = drop_empty_rows_and_columns(frame)
            yield frame, {"format": suffix, "sheet": sheet}
        return

    encoding = options.encoding or detect_encoding(file_path)
    sep = detect_separator(file_path, encoding)
    frame = pd.read_csv(file_path, sep=sep, dtype=object, encoding=encoding, engine="python")
    yield drop_empty_rows_and_columns(frame), {"format": suffix, "sheet": None, "encoding": encoding, "separator": sep}


def drop_empty_rows_and_columns(frame: pd.DataFrame) -> pd.DataFrame:
    frame = frame.dropna(axis=0, how="all").dropna(axis=1, how="all")
    frame.columns = [str(col).strip() for col in frame.columns]
    return frame


def detect_encoding(file_path: Path) -> str:
    best = from_path(file_path).best()
    return best.encoding if best and best.encoding else "utf-8-sig"


def detect_separator(file_path: Path, encoding: str) -> str | None:
    sample = file_path.read_text(encoding=encoding, errors="ignore")[:4096]
    counts = {sep: sample.count(sep) for sep in [",", "\t", ";", "|"]}
    sep, count = max(counts.items(), key=lambda item: item[1])
    return sep if count > 0 else r"\s+"
