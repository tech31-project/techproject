"""Regex DNA substring recognition using Python's regular-expression engine."""

import re
from typing import Dict, List, Pattern

from validators import clean_sequence


def find_matches(sequence: str, expression: str) -> List[Dict[str, object]]:
    """Return non-overlapping regex matches with one-based start positions.

    The sequence is DNA-validated before matching. Regex expressions may use
    normal Python syntax, but matches containing non-DNA symbols are excluded.
    Invalid expressions raise re.error for the UI to report.
    """
    text = clean_sequence(sequence)
    compiled: Pattern[str] = re.compile(expression, re.IGNORECASE)
    results = []
    for match in compiled.finditer(text):
        value = match.group(0)
        if value and all(base in "ATGC" for base in value):
            results.append({"match": value, "start": match.start() + 1,
                            "end": match.end(), "span": match.span()})
    return results
