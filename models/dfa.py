"""Deterministic Finite Automaton (DFA) for one DNA pattern.

For a pattern of length m the DFA has m + 1 states q0 ... qm.
State qi means: "the longest prefix of the pattern that is a suffix of the
text read so far has length i".  qm is the only accepting state.

The transition function is built from the pattern's prefix (failure) function.
Python's str.find, the "in" operator on strings and the re module are NOT used.
"""

from typing import Dict, List, Sequence, Tuple

ALPHABET = ("A", "T", "G", "C")


class DFA:
    def __init__(self, pattern: str, alphabet: Sequence[str] = ALPHABET) -> None:
        if not pattern:
            raise ValueError("pattern must not be empty")
        self.pattern = pattern
        self.alphabet = tuple(alphabet)
        self.m = len(pattern)
        self.states = list(range(self.m + 1))      # Q = {0 .. m}
        self.start = 0                              # q0
        self.accepting = {self.m}                   # F = {qm}
        self.delta = self._build_delta()            # (state, symbol) -> state

    # ------------------------------------------------------------------ build
    def _prefix_function(self) -> List[int]:
        """pi[k] = length of the longest proper prefix of pattern[:k+1]
        that is also a suffix of it."""
        p = self.pattern
        pi = [0] * self.m
        k = 0
        for i in range(1, self.m):
            while k > 0 and p[i] != p[k]:
                k = pi[k - 1]
            if p[i] == p[k]:
                k += 1
            pi[i] = k
        return pi

    def _build_delta(self) -> Dict[Tuple[int, str], int]:
        pi = self._prefix_function()
        delta = {}
        for state in self.states:
            for symbol in self.alphabet:
                if state < self.m and self.pattern[state] == symbol:
                    delta[(state, symbol)] = state + 1          # progress
                elif state == 0:
                    delta[(state, symbol)] = 0                  # nothing matched
                else:
                    fallback = pi[state - 1]                    # failure link
                    delta[(state, symbol)] = delta[(fallback, symbol)]
        return delta

    # -------------------------------------------------------------------- run
    def run(self, sequence: str) -> Tuple[List[int], List[dict]]:
        """Scan the sequence once, character by character.

        Returns (positions, trace).
        positions: 1-based start positions of every match (overlaps included).
        trace: list of dicts, one per character read.
        """
        state = self.start
        positions = []
        trace = []
        for index, symbol in enumerate(sequence):
            if (state, symbol) not in self.delta:
                raise ValueError(f"symbol {symbol!r} is not in the alphabet")
            new_state = self.delta[(state, symbol)]
            matched = new_state in self.accepting
            if matched:
                positions.append(index - self.m + 2)           # 1-based start
            trace.append({
                "step": index + 1,
                "symbol": symbol,
                "from": state,
                "to": new_state,
                "match": matched,
            })
            state = new_state
        return positions, trace

    def find_all(self, sequence: str) -> List[int]:
        """Return only the list of 1-based match positions."""
        return self.run(sequence)[0]

    # ---------------------------------------------------------------- display
    def formal_definition(self) -> str:
        lines = [
            f"DFA for pattern {self.pattern}  M = (Q, Sigma, delta, q0, F)",
            "  Q     = {" + ", ".join(f"q{s}" for s in self.states) + "}",
            "  Sigma = {" + ", ".join(self.alphabet) + "}",
            "  q0    = q0",
            f"  F     = {{q{self.m}}}",
            "  delta = see transition table",
        ]
        return "\n".join(lines)

    def transition_table(self) -> str:
        header = "State".ljust(8) + "".join(s.ljust(6) for s in self.alphabet)
        lines = [header, "-" * len(header)]
        for state in self.states:
            label = f"q{state}"
            if state == self.start:
                label = "->" + label
            if state in self.accepting:
                label = label + "*"
            row = label.ljust(8)
            for symbol in self.alphabet:
                row += f"q{self.delta[(state, symbol)]}".ljust(6)
            lines.append(row)
        lines.append("(-> start state, * accepting state)")
        return "\n".join(lines)
