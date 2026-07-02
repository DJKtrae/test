from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class FilterResult:
    data: Any
    metadata: dict[str, Any]
