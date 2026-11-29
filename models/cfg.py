"""Context-Free Grammar (CFG) for DNA sequence structure.

A CFG is a generator: it produces strings by repeatedly rewriting variables
with production rules.  Here it is used for WHOLE-STRING membership
("can this grammar generate the entire sequence?"), not for finding
substrings.  Recognition is done by searching for a leftmost derivation that
uses only the grammar's real production rules.

Two grammars are provided:
  BASIC_DNA_GRAMMAR     S -> AS | TS | GS | CS | eps      (all DNA strings)
  COMPLEMENTARY_GRAMMAR S -> ASt | TSA | GSC | CSG | eps   (nested complementary pairs)

Note: the complementary grammar is a simplified teaching model of nested
pairing.  It is NOT a model of real DNA folding.
"""

import sys
from typing import Dict, List, Optional, Sequence, Set, Tuple

EPSILON = "eps"


class CFG:
    """A context-free grammar with memoized leftmost membership search."""

    def __init__(self, name: str, variables: Set[str], terminals: Set[str],
                 productions: Dict[str, Sequence[Sequence[str]]],
                 start: str) -> None:
        self.name = name
        self.variables = set(variables)
        self.terminals = set(terminals)
        self.productions = {v: [tuple(rhs) for rhs in rules]
                            for v, rules in productions.items()}
        self.start = start

    # ------------------------------------------------------------ recognition
    def derive(self, string: str) -> Optional[List[Tuple[str, Tuple[str, ...]]]]:
        """Return the list of (variable, right-hand side) rules applied in a
        leftmost derivation of `string`, or None if the grammar cannot
        generate it."""
        needed = 4 * len(string) + 200
        if sys.getrecursionlimit() < needed:
            sys.setrecursionlimit(needed)
        return self._search((self.start,), 0, string, set(), set())

    def accepts(self, string: str) -> bool:
        return self.derive(string) is not None

    def _search(self, symbols: Tuple[str, ...], i: int, s: str,
                failed: Set[Tuple[Tuple[str, ...], int]],
                active: Set[Tuple[Tuple[str, ...], int]]
                ) -> Optional[List[Tuple[str, Tuple[str, ...]]]]:
        key = (symbols, i)
        if key in failed or key in active:
            return None
        # Every terminal still to be generated needs one unread input symbol.
        pending = sum(1 for x in symbols if x in self.terminals)
        if pending > len(s) - i:
            failed.add(key)
            return None
        if not symbols:
            if i == len(s):
                return []
            failed.add(key)
            return None
        head, rest = symbols[0], symbols[1:]
        if head in self.terminals:
            if i < len(s) and s[i] == head:
                result = self._search(rest, i + 1, s, failed, active)
                if result is not None:
                    return result
            failed.add(key)
            return None
        active.add(key)                       # guards against rule cycles
        for rhs in self.productions[head]:
            result = self._search(rhs + rest, i, s, failed, active)
            if result is not None:
                active.discard(key)
                return [(head, rhs)] + result
        active.discard(key)
        failed.add(key)
        return None

    # ------------------------------------------------------------- derivation
    def derivation_steps(self, string: str) -> Optional[List[str]]:
        """Return the sentential forms of a leftmost derivation as strings,
        e.g. ['S', 'A S T', 'A A S T T', ...], or None if not generated."""
        rules = self.derive(string)
        if rules is None:
            return None
        form = [self.start]
        steps = [" ".join(form)]
        for variable, rhs in rules:
            index = next(k for k, x in enumerate(form) if x in self.variables)
            form = form[:index] + list(rhs) + form[index + 1:]
            steps.append(" ".join(form) if form else EPSILON)
        return steps

    def format_derivation(self, string: str) -> Optional[str]:
        steps = self.derivation_steps(string)
        if steps is None:
            return None
        return "  " + "\n  => ".join(steps)

    # ---------------------------------------------------------------- display
    def rules_text(self) -> str:
        lines = []
        for variable, rules in self.productions.items():
            options = [" ".join(r) if r else EPSILON for r in rules]
            lines.append(f"  {variable} -> " + " | ".join(options))
        return "\n".join(lines)

    def formal_definition(self) -> str:
        return "\n".join([
            f"{self.name}   G = (V, Sigma, R, S)",
            "  V (variables)   = {" + ", ".join(sorted(self.variables)) + "}",
            "  Sigma (terminals) = {" + ", ".join(sorted(self.terminals)) + "}",
            f"  S (start symbol)  = {self.start}",
            "  R (production rules):",
            self.rules_text(),
        ])


_BASES = ("A", "T", "G", "C")

BASIC_DNA_GRAMMAR = CFG(
    name="Basic DNA grammar",
    variables={"S"},
    terminals=_BASES,
    productions={"S": [("A", "S"), ("T", "S"), ("G", "S"), ("C", "S"), ()]},
    start="S",
)

COMPLEMENTARY_GRAMMAR = CFG(
    name="Complementary DNA grammar",
    variables={"S"},
    terminals=_BASES,
    productions={"S": [("A", "S", "T"), ("T", "S", "A"),
                       ("G", "S", "C"), ("C", "S", "G"), ()]},
    start="S",
)
