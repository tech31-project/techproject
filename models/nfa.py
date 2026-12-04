"""Non-Deterministic Finite Automaton (NFA) for several DNA patterns.

Structure (no epsilon transitions):
  * q0 is the start state and has a self-loop on every symbol of Sigma.
    Because q0 is always active, a new match attempt can begin at every
    position of the input.
  * For each pattern a separate chain of states is attached to q0.
    The last state of each chain is an accepting state for that pattern.

The simulation keeps the SET of currently active states, so several
alternatives (several patterns and several start positions) are followed
at the same time.
"""

from typing import Dict, List, Sequence, Set, Tuple

ALPHABET = ("A", "T", "G", "C")


class NFA:
    def __init__(self, patterns: Sequence[str],
                 alphabet: Sequence[str] = ALPHABET) -> None:
        if not patterns:
            raise ValueError("at least one pattern is required")
        self.patterns = list(patterns)
        self.alphabet = tuple(alphabet)
        self.start = 0
        self.states = [0]
        self.labels = {0: "q0"}
        self.delta = {}              # (state, symbol) -> set of states
        self.accepting = {}          # state -> pattern it accepts
        for symbol in self.alphabet:
            self._add(0, symbol, 0)  # self-loop on q0
        self._build_chains()

    @staticmethod
    def epsilon_closure(states: Set[int], epsilon_transitions=None) -> Set[int]:
        """Return states reachable through zero or more epsilon transitions.

        The combined DNA pattern matcher has no epsilon edges by design;
        this helper supports teaching examples and generic NFA traces.
        """
        transitions = epsilon_transitions or {}
        closure = set(states)
        pending = list(states)
        while pending:
            state = pending.pop()
            for target in transitions.get(state, set()):
                if target not in closure:
                    closure.add(target)
                    pending.append(target)
        return closure

    def _add(self, source: int, symbol: str, target: int) -> None:
        self.delta.setdefault((source, symbol), set()).add(target)

    def _build_chains(self) -> None:
        for k, pattern in enumerate(self.patterns, start=1):
            previous = self.start
            for j, symbol in enumerate(pattern, start=1):
                state = len(self.states)
                self.states.append(state)
                self.labels[state] = f"p{k}_{j}"       # pattern k, j symbols read
                self._add(previous, symbol, state)
                previous = state
            self.accepting[previous] = pattern

    def step(self, active: Set[int], symbol: str) -> Set[int]:
        """Advance every active state on one symbol (set of states -> set)."""
        result = set()
        for state in active:
            result |= self.delta.get((state, symbol), set())
        return result

    # -------------------------------------------------------------------- run
    def run(self, sequence: str) -> Tuple[Dict[str, List[int]], List[dict]]:
        """Simulate the NFA on the sequence.

        Returns (matches, trace).
        matches: {pattern: [1-based start positions]} for every pattern.
        trace: list of dicts, one per character read.
        """
        matches = {p: [] for p in self.patterns}
        active = {self.start}
        trace = []
        for index, symbol in enumerate(sequence):
            if symbol not in self.alphabet:
                raise ValueError(f"symbol {symbol!r} is not in the alphabet")
            before = active
            active = self.step(active, symbol)
            found = []
            for state in sorted(active):
                if state in self.accepting:
                    pattern = self.accepting[state]
                    start = index - len(pattern) + 2          # 1-based start
                    matches[pattern].append(start)
                    found.append((pattern, start))
            trace.append({
                "step": index + 1,
                "symbol": symbol,
                "before": before,
                "after": active,
                "found": found,
            })
        for pattern in matches:
            matches[pattern].sort()
        return matches, trace

    def find_all(self, sequence: str) -> Dict[str, List[int]]:
        """Return {pattern: [positions]}."""
        return self.run(sequence)[0]

    # ---------------------------------------------------------------- display
    def label_set(self, states: Set[int]) -> str:
        """Readable form of a set of states, e.g. {q0, p1_1}."""
        names = [self.labels[s] for s in sorted(states)]
        return "{" + ", ".join(names) + "}"

    def formal_definition(self) -> str:
        accepting = ", ".join(
            f"{self.labels[s]} ({p})" for s, p in sorted(self.accepting.items())
        )
        return "\n".join([
            "NFA  N = (Q, Sigma, delta, q0, F)",
            "  Q     = {" + ", ".join(self.labels[s] for s in self.states) + "}",
            "  Sigma = {" + ", ".join(self.alphabet) + "}",
            "  q0    = q0 (self-loop on every symbol)",
            f"  F     = {{{accepting}}}",
            "  delta : Q x Sigma -> P(Q)   (a set of next states)",
        ])

    def transition_list(self) -> str:
        lines = []
        for (state, symbol), targets in sorted(self.delta.items()):
            lines.append(
                f"  delta({self.labels[state]}, {symbol}) = {self.label_set(targets)}"
            )
        return "\n".join(lines)
