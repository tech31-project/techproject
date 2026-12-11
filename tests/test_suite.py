"""A compact set of beginner-friendly checks for the DNA Studio.

Run from the project folder with: python -m unittest discover -v
Each method is one test case; subTest keeps related examples together.
"""

import itertools
import re
import unittest

from validators import ValidationError, clean_dna_input, clean_sequence
from models import (BASIC_DNA_GRAMMAR, COMPLEMENTARY_GRAMMAR, DFA, NFA,
                    PDAExecutionLimitExceeded, TuringMachine,
                    build_complementary_pda, find_matches, pda_from_cfg)
from models.diagrams import dfa_dot, nfa_dot, pda_dot, cfg_parse_tree_dot
from models.mutations import analyze_mutations
from models.regex_nfa import regex_to_thompson_nfa, RegexSyntaxError
from models.sequence_analysis import analyze, compare


class TestDNAStudio(unittest.TestCase):
    """One clear test per major feature group."""

    def test_input_cleaning_and_validation(self):
        sequence, _ = clean_dna_input(">sample\natg cgt\n")
        self.assertEqual(sequence, "ATGCGT")
        with self.assertRaises(ValidationError):
            clean_sequence("ATGX")
        with self.assertRaises(ValidationError):
            clean_sequence("")

    def test_dna_statistics_and_complements(self):
        result = analyze("ATGCGTAC")
        self.assertEqual(result["length"], 8)
        self.assertEqual(result["counts"], {"A": 2, "T": 2, "G": 2, "C": 2})
        self.assertEqual(result["GC %"], 50.0)
        self.assertEqual(result["AT %"], 50.0)
        self.assertEqual(result["reverse_complement"], "GTACGCAT")

    def test_sequence_comparison_finds_substitution_insertion_and_deletion(self):
        cases = [("ATGC", "ATTC", "Substitution"),
                 ("ATGC", "ATAGC", "Insertion"),
                 ("ATAGC", "ATGC", "Deletion")]
        for reference, sample, expected_type in cases:
            with self.subTest(reference=reference, sample=sample):
                edits = compare(reference, sample)
                self.assertEqual(edits[0]["type"], expected_type)
        self.assertEqual(compare("ATGC", "ATGC"), [])

    def test_dfa_finds_overlapping_and_missing_patterns(self):
        self.assertEqual(DFA("AA").find_all("AAAA"), [1, 2, 3])
        self.assertEqual(DFA("ATG").find_all("CCCC"), [])
        dfa = DFA("ATG")
        self.assertEqual(len(dfa.delta), len(dfa.states) * 4)

    def test_nfa_finds_multiple_patterns_and_epsilon_closure(self):
        nfa = NFA(["ATG", "TAA"])
        self.assertEqual(nfa.find_all("ATGTTAA"), {"ATG": [1], "TAA": [5]})
        self.assertEqual(NFA.epsilon_closure({0}, {0: {1}, 1: {2}}), {0, 1, 2})

    def test_nfa_and_dfa_agree_on_short_sequences(self):
        for letters in itertools.product("ATGC", repeat=3):
            sequence = "".join(letters)
            expected = DFA("AT").find_all(sequence)
            self.assertEqual(NFA(["AT"]).find_all(sequence)["AT"], expected)

    def test_regex_search_and_thompson_nfa(self):
        matches = find_matches("ATGCGTTAATAG", "ATG|TAA|TAG")
        self.assertEqual([item["start"] for item in matches], [1, 7, 10])
        nfa = regex_to_thompson_nfa("ATG|TAA")
        self.assertIn(nfa.start, nfa.states)
        self.assertIn(nfa.accept, nfa.states)
        with self.assertRaises(re.error):
            find_matches("ATGC", "(")
        with self.assertRaises(RegexSyntaxError):
            regex_to_thompson_nfa("A[TG")

    def test_turing_machine_accepts_rejects_and_records_moves(self):
        machine = TuringMachine("ATG")
        accepted, trace = machine.run("CCATG")
        self.assertTrue(accepted)
        self.assertTrue(any(step["move"] == "R" for step in trace))
        self.assertFalse(machine.run("CCCC")[0])

    def test_cfg_membership_and_leftmost_derivation(self):
        self.assertTrue(BASIC_DNA_GRAMMAR.accepts("ATGC"))
        self.assertTrue(COMPLEMENTARY_GRAMMAR.accepts("AATT"))
        self.assertFalse(COMPLEMENTARY_GRAMMAR.accepts("ATTA"))
        self.assertEqual(COMPLEMENTARY_GRAMMAR.derivation_steps("AATT"),
                         ["S", "A S T", "A A S T T", "A A T T"])

    def test_both_pdas_agree_with_complementary_grammar(self):
        machines = [build_complementary_pda(), pda_from_cfg(COMPLEMENTARY_GRAMMAR)]
        for sequence in ("AT", "GC", "AATT", "ATTA", "ATG"):
            expected = COMPLEMENTARY_GRAMMAR.accepts(sequence)
            with self.subTest(sequence=sequence):
                for machine in machines:
                    self.assertEqual(machine.accepts(sequence), expected)
        accepted, trace = machines[0].run("AATT")
        self.assertTrue(accepted)
        self.assertEqual(trace[-1]["state"], "q_accept")

    def test_pda_limit_reports_inconclusive_without_hanging(self):
        from models import CFG
        grammar = CFG("Expanding", {"S"}, set(), {"S": [("S", "S")]}, "S")
        machine = pda_from_cfg(grammar)
        with self.assertRaises(PDAExecutionLimitExceeded):
            machine.accepts("", max_configurations=20)

    def test_automata_diagrams_use_real_model_transitions(self):
        dfa_graph, _ = dfa_dot(DFA("AT"))
        nfa_graph, _ = nfa_dot(NFA(["AT"]))
        pda_graph = pda_dot(build_complementary_pda())
        self.assertIn('q0 -> q1', dfa_graph)
        self.assertIn('label="A"', nfa_graph)
        self.assertIn('->', pda_graph)

    def test_cfg_parse_tree_is_generated_for_accepted_sequence(self):
        dot, capped = cfg_parse_tree_dot(COMPLEMENTARY_GRAMMAR, "AATT")
        self.assertIsNotNone(dot)
        self.assertFalse(capped)
        self.assertIn('label="A"', dot)
        self.assertIn('label="T"', dot)

    def test_mutation_summary_recognizes_sequence_change(self):
        result = analyze_mutations("ATGGCC", "ATGGCT")
        self.assertGreater(result["total"], 0)
        self.assertEqual(len(result["edits"]), result["total"])

    def test_analysis_helpers_reject_invalid_sequence(self):
        with self.assertRaises(ValidationError):
            analyze("ATGN")
        with self.assertRaises(ValidationError):
            compare("ATGC", "ATGX")

    def test_dfa_diagram_marks_accepting_state(self):
        graph, capped = dfa_dot(DFA("AT"))
        self.assertFalse(capped)
        self.assertIn("doublecircle", graph)
        self.assertIn("__start -> q0", graph)


if __name__ == "__main__":
    unittest.main()
