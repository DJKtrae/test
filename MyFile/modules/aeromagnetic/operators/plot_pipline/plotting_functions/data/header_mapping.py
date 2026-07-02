from __future__ import annotations

from dataclasses import dataclass
from difflib import SequenceMatcher
from typing import Any, Iterable

import pandas as pd

from plotting_functions.common.constants import ELEMENT_SYMBOLS


STANDARD_HEADERS = {
    "sequence_no",
    "sample_id",
    "x_coord",
    "y_coord",
    "longitude",
    "latitude",
    "elevation",
    "value",
}

STANDARD_HEADER_ALIASES: dict[str, tuple[str, ...]] = {
    "sequence_no": (
        "sequence_no",
        "sequence",
        "seq",
        "seqno",
        "id",
        "no",
        "number",
        "序号",
        "样序",
        "编号序号",
    ),
    "sample_id": (
        "sample_id",
        "sampleid",
        "sample",
        "point_id",
        "pointid",
        "sample_no",
        "样号",
        "样品号",
        "样本号",
        "点号",
        "编号",
    ),
    "x_coord": (
        "x_coord",
        "xcoordinate",
        "x",
        "east",
        "easting",
        "x坐标",
        "横坐标",
        "横座标",
        "东坐标",
    ),
    "y_coord": (
        "y_coord",
        "ycoordinate",
        "y",
        "north",
        "northing",
        "y坐标",
        "纵坐标",
        "纵座标",
        "北坐标",
    ),
    "longitude": (
        "longitude",
        "longtitude",
        "lon",
        "lng",
        "经度",
        "经渡",
        "经坐标",
    ),
    "latitude": (
        "latitude",
        "lattitude",
        "latitide",
        "lat",
        "纬度",
        "维度",
        "纬坐标",
    ),
    "elevation": (
        "elevation",
        "altitude",
        "height",
        "z",
        "高程",
        "海拔",
        "标高",
    ),
    "value": (
        "value",
        "values",
        "grade",
        "concentration",
        "content",
        "assay",
        "result",
        "测值",
        "数值",
        "含量",
        "品位",
        "浓度",
        "结果",
    ),
}

_ALIAS_TO_STANDARD: dict[str, str] = {}
_ELEMENT_SYMBOLS_LOWER = {symbol.lower() for symbol in ELEMENT_SYMBOLS}


@dataclass(frozen=True)
class HeaderMatch:
    original_header: str
    normalized_header: str
    standard_header: str | None
    confidence: float


def normalize_header_text(value: Any) -> str:
    text = str(value).strip().lower()
    replacements = {
        "（": "(",
        "）": ")",
        "_": "",
        "-": "",
        ".": "",
        " ": "",
        "座标": "坐标",
        "坐標": "坐标",
        "經度": "经度",
        "緯度": "纬度",
        "經坐標": "经坐标",
        "緯坐標": "纬坐标",
    }
    for src, dst in replacements.items():
        text = text.replace(src, dst)
    return text


def _build_alias_map() -> dict[str, str]:
    mapping: dict[str, str] = {}
    for standard_name, aliases in STANDARD_HEADER_ALIASES.items():
        for alias in aliases:
            mapping[normalize_header_text(alias)] = standard_name
    return mapping


_ALIAS_TO_STANDARD = _build_alias_map()


def match_standard_header(header: Any) -> HeaderMatch:
    original = str(header).strip()
    normalized = normalize_header_text(original)
    exact = _ALIAS_TO_STANDARD.get(normalized)
    if exact is not None:
        return HeaderMatch(original, normalized, exact, 1.0)
    # Avoid mapping element-like short names (e.g. As, Ag, Co, Zn) into standard coordinate headers.
    # These should remain as data fields.
    if normalized in _ELEMENT_SYMBOLS_LOWER:
        return HeaderMatch(original, normalized, None, 0.0)

    best_standard: str | None = None
    best_score = 0.0
    for alias, standard_name in _ALIAS_TO_STANDARD.items():
        score = SequenceMatcher(None, normalized, alias).ratio()
        # Only apply substring boost for non-trivial tokens to avoid over-matching.
        if len(alias) >= 3 and len(normalized) >= 3 and (alias in normalized or normalized in alias):
            score = max(score, 0.9)
        if score > best_score:
            best_score = score
            best_standard = standard_name

    threshold = 0.74 if any(ord(ch) > 127 for ch in normalized) else 0.82
    if best_standard is not None and best_score >= threshold:
        if not _passes_semantic_guard(best_standard, normalized):
            return HeaderMatch(original, normalized, None, 0.0)
        return HeaderMatch(original, normalized, best_standard, best_score)
    return HeaderMatch(original, normalized, None, 0.0)


def clean_nonstandard_header(value: Any) -> str:
    text = str(value).strip()
    # Common artifact in geochem tables: element names with trailing underscores (e.g. As_)
    while text.endswith("_"):
        text = text[:-1]
    cleaned = text.strip()
    return cleaned or str(value).strip() or "column"


def _passes_semantic_guard(standard_header: str, normalized_header: str) -> bool:
    # Exact aliases are handled before this function is called. This guard is for fuzzy matches only.
    text = normalized_header
    if standard_header == "x_coord":
        tokens = ("x", "east", "easting", "横", "东", "坐标", "coord")
        return any(token in text for token in tokens)
    if standard_header == "y_coord":
        tokens = ("y", "north", "northing", "纵", "北", "坐标", "coord")
        return any(token in text for token in tokens)
    if standard_header == "longitude":
        tokens = ("lon", "lng", "long", "经")
        return any(token in text for token in tokens)
    if standard_header == "latitude":
        tokens = ("lat", "纬", "维")
        return any(token in text for token in tokens)
    if standard_header == "elevation":
        tokens = ("elev", "alt", "height", "高", "海拔", "标高", "z")
        return any(token in text for token in tokens)
    if standard_header == "value":
        tokens = ("value", "grade", "concentration", "content", "assay", "result", "测", "值", "含量", "品位", "浓度", "结果")
        return any(token in text for token in tokens)
    if standard_header == "sequence_no":
        tokens = ("seq", "序", "id", "no", "number")
        return any(token in text for token in tokens)
    if standard_header == "sample_id":
        tokens = ("sample", "point", "样", "点", "编号", "id")
        return any(token in text for token in tokens)
    return True


def build_header_matches(columns: Iterable[Any]) -> list[HeaderMatch]:
    return [match_standard_header(column) for column in columns]


def standardize_dataframe_headers(frame: pd.DataFrame) -> tuple[pd.DataFrame, list[HeaderMatch]]:
    standardized, _report = standardize_dataframe_headers_with_report(frame)
    matches = build_header_matches(frame.columns)
    return standardized, matches


def standardize_dataframe_headers_with_report(frame: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    matches = build_header_matches(frame.columns)
    rename_map: dict[str, str] = {}
    used_names: set[str] = set()
    report_rows: list[dict[str, object]] = []
    for index, match in enumerate(matches, start=1):
        target_name = match.standard_header or clean_nonstandard_header(match.original_header)
        unique_name = _dedupe_name(target_name, used_names)
        used_names.add(unique_name)
        rename_map[match.original_header] = unique_name
        report_rows.append(
            {
                "source_index": index,
                "source_original_header": match.original_header,
                "normalized_header": match.normalized_header,
                "matched_standard_header": match.standard_header,
                "match_confidence": float(match.confidence),
                "final_header": unique_name,
            }
        )
    report_frame = pd.DataFrame(report_rows)
    return frame.rename(columns=rename_map).copy(), report_frame


def resolve_standard_columns(frame: pd.DataFrame) -> dict[str, str]:
    resolved: dict[str, str] = {}
    for column in frame.columns:
        if column in STANDARD_HEADERS and column not in resolved:
            resolved[column] = str(column)
    return resolved


def resolve_requested_column(columns: Iterable[Any], requested: str) -> str:
    column_list = [str(column) for column in columns]
    if requested in column_list:
        return requested

    # If the requested name is an alias of a known standard header and that standard
    # header exists in the frame, return it directly.
    match = match_standard_header(requested)
    if match.standard_header is not None and match.standard_header in column_list:
        return match.standard_header

    normalized_requested = normalize_header_text(requested)
    for column in column_list:
        if normalize_header_text(column) == normalized_requested:
            return column

    best_column: str | None = None
    best_score = 0.0
    for column in column_list:
        score = SequenceMatcher(None, normalized_requested, normalize_header_text(column)).ratio()
        if score > best_score:
            best_score = score
            best_column = column
    if best_column is not None and best_score >= 0.82:
        return best_column
    available_columns = ", ".join(column_list)
    raise KeyError(f"Requested column not found: {requested}. Available columns: {available_columns}")


def detect_coordinate_mode(frame: pd.DataFrame, preferred_mode: str = "auto") -> tuple[str, str, str]:
    resolved = resolve_standard_columns(frame)
    preferred = str(preferred_mode or "auto").strip().lower()
    has_projected = "x_coord" in resolved and "y_coord" in resolved
    has_geographic = "longitude" in resolved and "latitude" in resolved

    if preferred == "projected":
        if not has_projected:
            raise ValueError("Projected coordinates were requested, but x_coord/y_coord were not detected.")
        return ("projected", resolved["x_coord"], resolved["y_coord"])

    if preferred == "geographic":
        if not has_geographic:
            raise ValueError("Geographic coordinates were requested, but longitude/latitude were not detected.")
        return ("geographic", resolved["longitude"], resolved["latitude"])

    if has_projected:
        return ("projected", resolved["x_coord"], resolved["y_coord"])
    if has_geographic:
        return ("geographic", resolved["longitude"], resolved["latitude"])
    raise ValueError("Could not detect coordinate columns. Expected x_coord/y_coord or longitude/latitude.")


def _dedupe_name(name: str, used_names: set[str]) -> str:
    if name not in used_names:
        return name
    index = 2
    candidate = f"{name}_{index}"
    while candidate in used_names:
        index += 1
        candidate = f"{name}_{index}"
    return candidate
