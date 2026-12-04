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


def clean_dna_input(raw: Optional[str], allow_u: bool = False):
    """Clean a raw DNA/FASTA input and report what was normalized or ignored.

    Returns (cleaned_sequence, notices). Raises ValidationError if empty or
    if characters outside A, C, G, T (and U when allow_u=True) remain.
    """
    if raw is None or not str(raw).strip():
        raise ValidationError("The DNA sequence is empty.")

    notices: List[str] = []
    lines = str(raw).splitlines()
    header_count = sum(1 for line in lines if line.lstrip().startswith(">"))
    body_lines = [line for line in lines if not line.lstrip().startswith(">")]
    if header_count:
        notices.append(f"Ignored {header_count} FASTA header line(s) starting with '>'.")

    joined = "".join(body_lines)
    whitespace_count = sum(1 for ch in joined if ch.isspace())
    if whitespace_count:
        notices.append(f"Removed {whitespace_count} whitespace/newline character(s).")

    compact = "".join(joined.split())
    if not compact:
        raise ValidationError("The DNA sequence is empty after removing FASTA headers and whitespace.")

    if any(ch.islower() for ch in compact):
        notices.append("Converted lowercase letters to uppercase.")
    upper = compact.upper()

    if allow_u and "U" in upper:
        u_count = upper.count("U")
        upper = upper.replace("U", "T")
        notices.append(f"Converted {u_count} RNA uracil base(s) 'U' to 'T'.")

    _check_bases(upper, "the DNA sequence")
    return upper, notices
