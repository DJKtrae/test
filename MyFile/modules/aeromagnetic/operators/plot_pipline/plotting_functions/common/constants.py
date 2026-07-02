from __future__ import annotations

import re


SUPPORTED_EXTENSIONS = {".txt", ".csv", ".xls", ".xlsx"}
MISSING_TOKENS = {"", "nan", "none", "null", "-", "--", "/", "未测", "缺失"}
NON_DETECT_PATTERNS = (
    re.compile(r"^\s*[<≤]\s*([-+]?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?)\s*$"),
    re.compile(r"^\s*(?:nd|n\.d\.|未检出|低于检出限)\s*$", re.IGNORECASE),
)
ELEMENT_SYMBOLS = {
    "Ag", "Al", "As", "Au", "B", "Ba", "Be", "Bi", "Br", "C", "Ca", "Cd", "Ce", "Cl", "Co", "Cr", "Cs", "Cu",
    "Dy", "Er", "Eu", "F", "Fe", "Ga", "Gd", "Ge", "Hf", "Hg", "Ho", "I", "In", "Ir", "K", "La", "Li", "Lu",
    "Mg", "Mn", "Mo", "N", "Na", "Nb", "Nd", "Ni", "P", "Pb", "Pd", "Pr", "Pt", "Rb", "Re", "S", "Sb", "Sc",
    "Se", "Si", "Sm", "Sn", "Sr", "Ta", "Tb", "Te", "Th", "Ti", "Tl", "Tm", "U", "V", "W", "Y", "Yb", "Zn", "Zr",
}
