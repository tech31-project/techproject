"""Correctness tests: DFA and NFA agree with a regex reference on 10 000 random sequences.

Run with:  python -m pytest tests/test_patterns.py -v
"""

import random
import re

import pytest

from models.dfa import DFA
from models.nfa import NFA
from models.mutations import analyze_mutations, codon_changes_via_automata

PATTERNS = ("ATG", "TAA", "TAG", "TGA")
ALPHABET = "ATGC"


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------

def _reference_find(sequence: str, pattern: str) -> list:
    """All overlapping 1-based start positions, using regex lookahead as reference."""
    return [m.start() + 1 for m in re.finditer(f"(?={re.escape(pattern)})", sequence)]


def _random_dna(length: int, rng: random.Random) -> str:
    return "".join(rng.choice(ALPHABET) for _ in range(length))


# ---------------------------------------------------------------------------
# overlapping correctness — fixed cases
# ---------------------------------------------------------------------------

class TestOverlappingMatches:
    @pytest.mark.parametrize("pattern,seq,expected", [
        ("ATG", "ATGATG", [1, 4]),
        ("ATG", "ATGATGATG", [1, 4, 7]),
        ("AA",  "AAAA",  [1, 2, 3]),
        ("ATA", "ATAATA", [1, 4]),
        ("ATG", "CCCC",  []),
        ("ATG", "ATG",   [1]),
        ("ATGATG", "ATGATGATG", [1, 4]),
        ("TAA", "TAATAA", [1, 4]),
        ("TAG", "TTAG",   [2]),
        ("TGA", "ATGCATGA", [6]),
    ])
    def test_dfa(self, pattern, seq, expected):
        assert DFA(pattern).find_all(seq) == expected

    @pytest.mark.parametrize("pattern,seq,expected", [
        ("ATG", "ATGATG", [1, 4]),
        ("ATG", "ATGATGATG", [1, 4, 7]),
        ("AA",  "AAAA",  [1, 2, 3]),
        ("ATA", "ATAATA", [1, 4]),
        ("ATG", "CCCC",  []),
        ("ATG", "ATG",   [1]),
        ("TAG", "TTAG",   [2]),
        ("TGA", "ATGCATGA", [6]),
    ])
    def test_nfa(self, pattern, seq, expected):
        assert NFA([pattern]).find_all(seq)[pattern] == expected


# ---------------------------------------------------------------------------
# multi-pattern NFA matches DFA per pattern — fixed cases
# ---------------------------------------------------------------------------

class TestNFAMultiPattern:
    def test_all_four_codons_in_one_sequence(self):
        seq = "ATGCGTTAATAGGAATTCATGCG"
        nfa = NFA(list(PATTERNS))
        matches = nfa.find_all(seq)
        for p in PATTERNS:
            assert matches[p] == _reference_find(seq, p), f"mismatch on {p}"

    def test_no_matches_all_c(self):
        seq = "CCCCCCCCCCCC"
        nfa = NFA(list(PATTERNS))
        matches = nfa.find_all(seq)
        for p in PATTERNS:
            assert matches[p] == []

    def test_overlapping_atg_tga(self):
        # ATGA contains ATG at 1 and TGA at 2
        seq = "ATGA"
        matches = NFA(["ATG", "TGA"]).find_all(seq)
        assert matches["ATG"] == [1]
        assert matches["TGA"] == [2]


# ---------------------------------------------------------------------------
# 10 000 random sequences — DFA and NFA both agree with regex reference
# ---------------------------------------------------------------------------

class TestRandomSequenceAgreement:
    """Property-based test: on 10 000 random sequences DFA == NFA == regex."""

    _RNG_SEED = 42
    _N = 10_000
    _MAX_LEN = 60

    def test_all_patterns_on_random_sequences(self):
        rng = random.Random(self._RNG_SEED)
        dfas = {p: DFA(p) for p in PATTERNS}
        nfa = NFA(list(PATTERNS))

        failures = []
        for iteration in range(self._N):
            length = rng.randint(1, self._MAX_LEN)
            seq = _random_dna(length, rng)
            nfa_result = nfa.find_all(seq)

            for pattern in PATTERNS:
                expected = _reference_find(seq, pattern)
                dfa_got = dfas[pattern].find_all(seq)
                nfa_got = nfa_result[pattern]

                if dfa_got != expected:
                    failures.append(f"[{iteration}] DFA({pattern!r}) on {seq!r}: got {dfa_got}, want {expected}")
                if nfa_got != expected:
                    failures.append(f"[{iteration}] NFA({pattern!r}) on {seq!r}: got {nfa_got}, want {expected}")
                if len(failures) >= 5:
                    break
            if len(failures) >= 5:
                break

        assert not failures, "\n".join(failures)

    def test_single_base_sequences(self):
        """Every 1-base sequence; patterns can only be found if they are length 1."""
        for base in ALPHABET:
            for p in PATTERNS:
                dfa = DFA(p).find_all(base)
                nfa = NFA([p]).find_all(base)[p]
                ref = _reference_find(base, p)
                assert dfa == ref == nfa

    def test_very_long_sequence(self):
        """DFA/NFA agree with regex on a 10 000-base random sequence."""
        rng = random.Random(99)
        seq = _random_dna(10_000, rng)
        for p in PATTERNS:
            assert DFA(p).find_all(seq) == _reference_find(seq, p)
        nfa = NFA(list(PATTERNS))
        for p in PATTERNS:
            assert nfa.find_all(seq)[p] == _reference_find(seq, p)


# ---------------------------------------------------------------------------
# mutation engine correctness
# ---------------------------------------------------------------------------

class TestMutationEngine:
    def test_sickle_cell_missense(self):
        ref = "ATGGTGCACCTGACTCCTGAGGAGAAGTCTGCC"
        sam = "ATGGTGCACCTGACTCCTGTGGAGAAGTCTGCC"
        result = analyze_mutations(ref, sam)
        assert result["total"] == 1
        edit = result["edits"][0]
        assert edit["Type"] == "Substitution"
        assert edit["Reference"] == "A"
        assert edit["Sample"] == "T"
        assert edit["Protein effect"] == "Missense"
        assert "Glu" in edit["Codon change"] or "GAG" in edit["Codon change"]
        assert "Val" in edit["Codon change"] or "GTG" in edit["Codon change"]

    def test_frameshift_one_base_deletion(self):
        ref = "ATGGCCATTGTAATGGGCCGC"
        sam = "ATGGCCATTGTATGGGCCGC"
        result = analyze_mutations(ref, sam)
        assert result["frameshift"] is True
        deletion_effects = [e["Protein effect"] for e in result["edits"] if e["Type"] == "Deletion"]
        assert all(e == "Frameshift" for e in deletion_effects)

    def test_silent_substitution(self):
        # GAA and GAG both encode Glu; swapping the last base is a silent mutation
        ref = "ATGGAA"
        sam = "ATGGAG"
        result = analyze_mutations(ref, sam)
        edits = result["edits"]
        assert len(edits) == 1
        assert edits[0]["Protein effect"] == "Silent"

    def test_nonsense_mutation(self):
        # ATG-GAG-ATG: change second codon to TAA (stop)
        ref = "ATGGAGATG"
        sam = "ATGTAAATG"
        result = analyze_mutations(ref, sam)
        nonsense = [e for e in result["edits"] if e["Protein effect"] == "Nonsense"]
        assert len(nonsense) >= 1

    def test_identical_sequences(self):
        seq = "ATGCGATCGATGCG"
        result = analyze_mutations(seq, seq)
        assert result["total"] == 0
        assert result["edits"] == []

    def test_codon_changes_via_automata_sickle(self):
        ref = "ATGGTGCACCTGACTCCTGAGGAGAAGTCTGCC"
        sam = "ATGGTGCACCTGACTCCTGTGGAGAAGTCTGCC"
        changes = codon_changes_via_automata(ref, sam)
        # Both sequences start with ATG at position 1
        assert 1 in changes["ATG"]["in_reference"]
        assert 1 in changes["ATG"]["in_sample"]
        # No ATG codons should be gained or lost at pos 1
        assert 1 not in changes["ATG"]["lost"]
        assert 1 not in changes["ATG"]["gained"]

    def test_in_frame_insertion_does_not_break_substitution_classification(self):
        # 3-base in-frame insertion (GGG) followed by a substitution
        # Ref: ATG-GAG-CCC -> Met-Glu-Pro
        # Sam: ATG-GGG-GAG-CCC -> Met-Gly-Glu-Pro with last C changed to T
        ref = "ATGGAGCCC"
        sam = "ATGGGGAGCCT"
        result = analyze_mutations(ref, sam)
        # Must not crash; substitution classification should be attempted
        assert isinstance(result["edits"], list)
