from __future__ import annotations

import math
from typing import Any

import pandas as pd

from .constants import MISSING_TOKENS, NON_DETECT_PATTERNS


def clean_value(value: Any) -> tuple[float | None, bool, float | None, str | None]:
    if pd.isna(value):
        return None, False, None, None
    text = str(value).strip()
    if text.lower() in MISSING_TOKENS:
        return None, False, None, text
    for pattern in NON_DETECT_PATTERNS:
        match = pattern.match(text)
        if match and match.groups():
            limit = float(match.group(1))
            return limit / 2.0, True, limit, text
        if match:
            return None, True, None, text
    text = text.replace(",", "")
    try:
        number = float(text)
    except ValueError:
        return None, False, None, str(value)
    if math.isfinite(number):
        return number, False, None, None
    return None, False, None, str(value)
