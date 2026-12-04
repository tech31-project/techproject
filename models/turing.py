"""Deterministic one-tape Turing machine for DNA substring recognition.

The machine uses KMP-style prefix states as its control and reads each tape
cell through explicit TM transitions. It never calls string search.
"""

from typing import Dict, List, Tuple

from .dfa import DFA

BLANK = "□"
Transition = Tuple[str, str, str, str, str]


class TuringMachine:
    """A deterministic TM whose head scans right and halts on accept/reject."""

    def __init__(self, pattern: str) -> None:
        self.dfa = DFA(pattern)
        self.start_state = "q0"
        self.accept_state = "ACCEPT"
        self.reject_state = "REJECT"
        self.transitions: Dict[Tuple[str, str], Transition] = {}
        for state in self.dfa.states:
            for symbol in self.dfa.alphabet:
                target = self.dfa.delta[(state, symbol)]
                self.transitions[(f"q{state}", symbol)] = (
                    f"q{state}", symbol, f"q{target}", symbol, "R")
            self.transitions[(f"q{state}", BLANK)] = (
                f"q{state}", BLANK, self.reject_state, BLANK, "S")
        for symbol in self.dfa.alphabet + (BLANK,):
            self.transitions[(f"q{self.dfa.m}", symbol)] = (
                f"q{self.dfa.m}", symbol, self.accept_state, symbol, "S")

    def run(self, sequence: str) -> Tuple[bool, List[dict]]:
        """Execute transitions and return (accepted, tape/head/state history)."""
        tape = list(sequence) + [BLANK]
        head, state, history = 0, self.start_state, []
        while state not in (self.accept_state, self.reject_state):
            symbol = tape[head] if head < len(tape) else BLANK
            transition = self.transitions[(state, symbol)]
            _, read, next_state, write, move = transition
            tape[head] = write
            history.append({"state": state, "head": head, "read": read,
                            "write": write, "move": move,
                            "tape": "".join(tape), "next_state": next_state})
            state = next_state
            if move == "R":
                head += 1
        return state == self.accept_state, history
