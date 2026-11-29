"""Input validation for the DNA Sequence Pattern Recognition System.

Every function either returns cleaned data or raises ValidationError with a
clear message. Nothing in this module prints or reads input, so the rest of
the program can decide how to show errors.
"""

from typing import List, Optional, Sequence

VALID_BASES = "ATGC"


class ValidationError(ValueError):
    """Raised when user input is not a valid DNA sequence or pattern."""


def _check_bases(text: str, label: str) -> None:
    """Raise ValidationError if text contains anything except A, T, G, C."""
    bad = []
    for ch in text:
        if ch not in VALID_BASES and ch not in bad:
            bad.append(ch)
    if bad:
        shown = ", ".join(repr(ch) for ch in bad)
        raise ValidationError(
            f"Invalid character(s) in {label}: {shown}. "
            f"Only A, T, G and C are allowed."
        )


def clean_sequence(raw: Optional[str]) -> str:
    """Return an uppercase DNA sequence with all whitespace removed.

    "ATGCGTTAA TAG" -> "ATGCGTTAATAG"
    """
    if raw is None:
        raise ValidationError("The DNA sequence is empty.")
    text = "".join(str(raw).split()).upper()
    if text == "":
        raise ValidationError("The DNA sequence is empty.")
    _check_bases(text, "the DNA sequence")
    return text


def clean_pattern(raw: Optional[str]) -> str:
    """Return one uppercase pattern (surrounding spaces are ignored)."""
    if raw is None:
        raise ValidationError("The pattern is empty.")
    text = str(raw).strip().upper()
    if text == "":
        raise ValidationError("The pattern is empty.")
    _check_bases(text, "the pattern")
    return text


def clean_patterns(raw: Optional[str]) -> List[str]:
    """Return a list of unique uppercase patterns.

    Patterns may be separated by commas and/or spaces: "atg, taa tag".
    Duplicates are dropped; the original order is kept.
    """
    if raw is None:
        raise ValidationError("No patterns were entered.")
    pieces = str(raw).replace(",", " ").split()
    if not pieces:
        raise ValidationError("No patterns were entered.")
    patterns = []
    for piece in pieces:
        pattern = clean_pattern(piece)
        if pattern not in patterns:
            patterns.append(pattern)
    return patterns


def longer_than_sequence(patterns: Sequence[str], sequence: str) -> List[str]:
    """Return the patterns that are longer than the sequence (cannot match)."""
    return [p for p in patterns if len(p) > len(sequence)]
