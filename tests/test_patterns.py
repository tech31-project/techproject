"""Test suite for the DNA Sequence Pattern Recognition System.

Run from the project folder with:
    python -m unittest discover -v

Each test documents its input and expected output in its docstring.
"""

import itertools
import random
import re
import unittest

from validators import (ValidationError, clean_sequence, clean_pattern,
                        clean_patterns, longer_than_sequence)
from models import (CFG, DFA, NFA, BASIC_DNA_GRAMMAR, COMPLEMENTARY_GRAMMAR,
                    PDAExecutionLimitExceeded,
                    TuringMachine, build_complementary_pda, find_matches,
                    pda_from_cfg)


def dfa_positions(sequence, pattern):
    return DFA(pattern).find_all(sequence)


def nfa_positions(sequence, patterns):
    return NFA(patterns).find_all(sequence)


def naive_positions(sequence, pattern):
    """Reference answer written with plain loops (used only to check the models)."""
    m = len(pattern)
    return [i + 1 for i in range(len(sequence) - m + 1)
            if all(sequence[i + k] == pattern[k] for k in range(m))]


class TestPatternRecognition(unittest.TestCase):

    # 1
    def test_01_pattern_appears_once(self):
        """Input: ATGCCC, ATG   Expected: [1] (DFA and NFA)"""
        self.assertEqual(dfa_positions("ATGCCC", "ATG"), [1])
        self.assertEqual(nfa_positions("ATGCCC", ["ATG"])["ATG"], [1])

    # 2
    def test_02_pattern_appears_multiple_times(self):
        """Input: ATGCGTATG, ATG   Expected: [1, 7] (DFA and NFA)"""
        self.assertEqual(dfa_positions("ATGCGTATG", "ATG"), [1, 7])
        self.assertEqual(nfa_positions("ATGCGTATG", ["ATG"])["ATG"], [1, 7])

    # 3
    def test_03_overlapping_occurrences(self):
        """Input: AAAA, AA -> [1,2,3];  ATATAT, ATA -> [1,3] (DFA and NFA)"""
        self.assertEqual(dfa_positions("AAAA", "AA"), [1, 2, 3])
        self.assertEqual(nfa_positions("AAAA", ["AA"])["AA"], [1, 2, 3])
        self.assertEqual(dfa_positions("ATATAT", "ATA"), [1, 3])
        self.assertEqual(nfa_positions("ATATAT", ["ATA"])["ATA"], [1, 3])

    # 4
    def test_04_pattern_does_not_exist(self):
        """Input: AAAA, ATG   Expected: [] (DFA and NFA)"""
        self.assertEqual(dfa_positions("AAAA", "ATG"), [])
        self.assertEqual(nfa_positions("AAAA", ["ATG"])["ATG"], [])

    # 5
    def test_05_pattern_matches_entire_sequence(self):
        """Input: ATGC, ATGC   Expected: [1] (DFA and NFA)"""
        self.assertEqual(dfa_positions("ATGC", "ATGC"), [1])
        self.assertEqual(nfa_positions("ATGC", ["ATGC"])["ATGC"], [1])

    # 6
    def test_06_pattern_longer_than_sequence(self):
        """Input: AT, ATGC   Expected: [] and the validator reports it as too long"""
        self.assertEqual(dfa_positions("AT", "ATGC"), [])
        self.assertEqual(nfa_positions("AT", ["ATGC"])["ATGC"], [])
        self.assertEqual(longer_than_sequence(["ATGC", "A"], "AT"), ["ATGC"])

    # 7
    def test_07_invalid_dna_characters(self):
        """Input: ATGX, AT1G, 'AT-G' (sequences) and 'AXG' (pattern)
        Expected: ValidationError for each"""
        for bad in ["ATGX", "AT1G", "AT-G", "ATGN"]:
            with self.assertRaises(ValidationError):
                clean_sequence(bad)
        with self.assertRaises(ValidationError):
            clean_pattern("AXG")
        with self.assertRaises(ValidationError):
            clean_patterns("ATG, TXA")

    # 8
    def test_08_lowercase_input(self):
        """Input: atgcgtatg, pattern atg   Expected: cleaned to uppercase, positions [1, 7]"""
        sequence = clean_sequence("atgcgtatg")
        pattern = clean_pattern("atg")
        self.assertEqual(sequence, "ATGCGTATG")
        self.assertEqual(pattern, "ATG")
        self.assertEqual(dfa_positions(sequence, pattern), [1, 7])

    # 9
    def test_09_multiple_search_patterns(self):
        """Input: 'ATGCGTTAA TAG' (space removed), patterns ATG, TAA, TAG
        Expected: {ATG: [1], TAA: [7], TAG: [10]}"""
        sequence = clean_sequence("ATGCGTTAA TAG")
        self.assertEqual(sequence, "ATGCGTTAATAG")
        patterns = clean_patterns("atg, taa tag")
        self.assertEqual(patterns, ["ATG", "TAA", "TAG"])
        self.assertEqual(nfa_positions(sequence, patterns),
                         {"ATG": [1], "TAA": [7], "TAG": [10]})
        # patterns that overlap each other and one that is a prefix of another
        self.assertEqual(nfa_positions("ATGATG", ["AT", "ATG", "TGA"]),
                         {"AT": [1, 4], "ATG": [1, 4], "TGA": [2]})

    # 10
    def test_10_empty_input(self):
        """Input: '', '   ' (sequence); '' (pattern); '', ',' (pattern list)
        Expected: ValidationError for each"""
        for empty in ["", "   ", None]:
            with self.assertRaises(ValidationError):
                clean_sequence(empty)
        with self.assertRaises(ValidationError):
            clean_pattern("")
        with self.assertRaises(ValidationError):
            clean_pattern("   ")
        for empty in ["", " ", ",", " , "]:
            with self.assertRaises(ValidationError):
                clean_patterns(empty)

    def test_10b_whitespace_and_duplicate_pattern_normalization(self):
        """Tabs/newlines are accepted as separators; duplicates keep first order."""
        self.assertEqual(clean_sequence(" at\n gc "), "ATGC")
        self.assertEqual(clean_patterns("atg,\nATG\ttaa"), ["ATG", "TAA"])

    # 14
    def test_14_dfa_and_nfa_identical(self):
        """Input: fixed examples plus 300 seeded random sequences/patterns
        Expected: DFA, NFA and the plain-loop reference give the same positions"""
        cases = [("ATGCGTATG", "ATG"), ("AAAA", "AA"), ("ATATAT", "ATAT"),
                 ("CGTCGTCGT", "CGT"), ("TTGCTTGC", "TTGC"), ("GGGG", "GGG")]
        for sequence, pattern in cases:
            self.assertEqual(dfa_positions(sequence, pattern),
                             nfa_positions(sequence, [pattern])[pattern])
        rng = random.Random(2026)
        for _ in range(300):
            sequence = "".join(rng.choice("ATGC") for _ in range(rng.randint(1, 30)))
            pattern = "".join(rng.choice("ATGC") for _ in range(rng.randint(1, 4)))
            expected = naive_positions(sequence, pattern)
            self.assertEqual(dfa_positions(sequence, pattern), expected)
            self.assertEqual(nfa_positions(sequence, [pattern])[pattern], expected)

    def test_14b_multi_pattern_nfa_equals_separate_dfas(self):
        """Input: 200 random sequences with patterns ATG, TAA, TAG, CGT, TTGC
        Expected: the combined NFA equals one DFA per pattern"""
        patterns = ["ATG", "TAA", "TAG", "CGT", "TTGC"]
        rng = random.Random(7)
        for _ in range(200):
            sequence = "".join(rng.choice("ATGC") for _ in range(rng.randint(1, 40)))
            combined = nfa_positions(sequence, patterns)
            for pattern in patterns:
                self.assertEqual(combined[pattern], dfa_positions(sequence, pattern))


class TestDFAStructure(unittest.TestCase):

    def test_dfa_transition_table_for_atg(self):
        """Input: pattern ATG   Expected: 4 states, accepting {3}, known delta"""
        dfa = DFA("ATG")
        self.assertEqual(dfa.states, [0, 1, 2, 3])
        self.assertEqual(dfa.accepting, {3})
        expected = {
            0: {"A": 1, "T": 0, "G": 0, "C": 0},
            1: {"A": 1, "T": 2, "G": 0, "C": 0},
            2: {"A": 1, "T": 0, "G": 3, "C": 0},
            3: {"A": 1, "T": 0, "G": 0, "C": 0},
        }
        for state, row in expected.items():
            for symbol, target in row.items():
                self.assertEqual(dfa.delta[(state, symbol)], target)

    def test_dfa_is_deterministic_and_complete(self):
        """Input: pattern TTGC   Expected: exactly one transition per (state, symbol)"""
        dfa = DFA("TTGC")
        self.assertEqual(len(dfa.delta), len(dfa.states) * 4)


class TestNFAStructure(unittest.TestCase):

    def test_epsilon_closure_follows_transitive_edges(self):
        self.assertEqual(NFA.epsilon_closure({0}, {0: {1}, 1: {2}}), {0, 1, 2})

    def test_nfa_tracks_several_active_states(self):
        """Input: AATA with patterns AAT, ATA   Expected: more than one state
        is active at the same time (genuine non-determinism)"""
        nfa = NFA(["AAT", "ATA"])
        _, trace = nfa.run("AATA")
        self.assertTrue(any(len(row["after"]) > 2 for row in trace))
        self.assertEqual(nfa.find_all("AATA"), {"AAT": [1], "ATA": [2]})

    def test_nfa_q0_has_self_loops(self):
        """Input: any patterns   Expected: q0 loops on every symbol"""
        nfa = NFA(["ATG"])
        for symbol in "ATGC":
            self.assertIn(0, nfa.delta[(0, symbol)])


class TestCFG(unittest.TestCase):

    # 11
    def test_11_basic_cfg_accepts_valid_dna(self):
        """Input: ATGC, A, GGGTTTCCCAAA, and the empty string
        Expected: ACCEPTED by S -> AS | TS | GS | CS | eps"""
        for text in ["ATGC", "A", "GGGTTTCCCAAA", ""]:
            self.assertTrue(BASIC_DNA_GRAMMAR.accepts(text), text)

    def test_11b_basic_cfg_rejects_non_dna(self):
        """Input: ATGX, hello   Expected: REJECTED"""
        for text in ["ATGX", "HELLO", "AT G"]:
            self.assertFalse(BASIC_DNA_GRAMMAR.accepts(text), text)

    # 12
    def test_12_complementary_cfg_accepts_valid_strings(self):
        """Input: AT, TA, GC, CG, AATT, ATAT, GCGC, GATC, CTAG
        Expected: ACCEPTED (each is generated by S -> ASt | TSA | GSC | CSG | eps)"""
        for text in ["AT", "TA", "GC", "CG", "AATT", "ATAT", "GCGC", "GATC", "CTAG"]:
            self.assertTrue(COMPLEMENTARY_GRAMMAR.accepts(text), text)

    def test_12b_derivation_matches_the_rules(self):
        """Input: AATT   Expected: S => A S T => A A S T T => A A T T"""
        self.assertEqual(COMPLEMENTARY_GRAMMAR.derivation_steps("AATT"),
                         ["S", "A S T", "A A S T T", "A A T T"])

    # 13
    def test_13_complementary_cfg_rejects_invalid_strings(self):
        """Input: ATTA, GCTA, AA, ATG, A, ATC, AATA
        Expected: REJECTED (note: ATTA and GCTA are NOT generated)"""
        for text in ["ATTA", "GCTA", "AA", "ATG", "A", "ATC", "AATA"]:
            self.assertFalse(COMPLEMENTARY_GRAMMAR.accepts(text), text)
        self.assertIsNone(COMPLEMENTARY_GRAMMAR.derivation_steps("ATTA"))

    def test_13b_complementary_cfg_matches_the_definition(self):
        """Input: all DNA strings up to length 8
        Expected: accepted exactly when string = w + complement(reverse(w))"""
        comp = {"A": "T", "T": "A", "G": "C", "C": "G"}
        for length in range(0, 9):
            for letters in itertools.product("ATGC", repeat=length):
                text = "".join(letters)
                half = len(text) // 2
                expected = (len(text) % 2 == 0 and
                            text[half:] == "".join(comp[c] for c in reversed(text[:half])))
                self.assertEqual(COMPLEMENTARY_GRAMMAR.accepts(text), expected, text)


class TestPDA(unittest.TestCase):

    def test_pda_epsilon_expansion_is_inconclusive_at_limit(self):
        """Unbounded epsilon expansion stops with a distinct limit exception."""
        expanding_grammar = CFG(
            name="Epsilon expansion",
            variables={"S"},
            terminals=set(),
            productions={"S": [("S", "S")]},
            start="S",
        )
        pda = pda_from_cfg(expanding_grammar)
        with self.assertRaises(PDAExecutionLimitExceeded) as caught:
            pda.accepts("", max_configurations=25)
        self.assertEqual(caught.exception.limit, 25)

    def test_pda_rejects_invalid_configuration_limits(self):
        """A zero limit is invalid rather than an immediate rejection."""
        pda = build_complementary_pda()
        with self.assertRaises(ValueError):
            pda.run("AT", max_configurations=0)

    def test_pda_agrees_with_grammar(self):
        """Input: every DNA string up to length 6
        Expected: grammar, hand-designed PDA and CFG-to-PDA machine all agree"""
        pda = build_complementary_pda()
        general = pda_from_cfg(COMPLEMENTARY_GRAMMAR)
        for length in range(0, 7):
            for letters in itertools.product("ATGC", repeat=length):
                text = "".join(letters)
                expected = COMPLEMENTARY_GRAMMAR.accepts(text)
                self.assertEqual(pda.accepts(text), expected, text)
                self.assertEqual(general.accepts(text), expected, text)

    def test_pda_basic_grammar(self):
        """Input: ATGC, ATGX   Expected: accepted / rejected by the PDA built from Grammar A"""
        general = pda_from_cfg(BASIC_DNA_GRAMMAR)
        self.assertTrue(general.accepts("ATGC"))
        self.assertFalse(general.accepts("ATGX"))

    def test_pda_trace_ends_with_empty_stack_bottom(self):
        """Input: AATT   Expected: accepting computation ends in q_accept with an empty stack"""
        accepted, trace = build_complementary_pda().run("AATT")
        self.assertTrue(accepted)
        self.assertEqual(trace[-1]["state"], "q_accept")
        self.assertEqual(trace[-1]["stack"], ())


class TestNewCoreModels(unittest.TestCase):

    def test_regex_matches_positions_and_rejects_bad_expression(self):
        found = find_matches("ATGCGTATG", "ATG")
        self.assertEqual([item["start"] for item in found], [1, 7])
        with self.assertRaises(re.error):
            find_matches("ATGC", "(")
        with self.assertRaises(ValidationError):
            find_matches("ATGX", "ATG")

    def test_turing_machine_accepts_and_rejects_by_transitions(self):
        machine = TuringMachine("ATG")
        accepted, history = machine.run("CATGC")
        self.assertTrue(accepted)
        self.assertTrue(history)
        self.assertTrue(any(step["move"] == "R" for step in history))
        self.assertTrue(machine.run("ATG")[0])
        self.assertTrue(machine.run("CCATG")[0])
        self.assertFalse(machine.run("CCCC")[0])


if __name__ == "__main__":
    unittest.main()
