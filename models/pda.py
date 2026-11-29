"""Pushdown Automaton (PDA): the machine model for context-free languages.

The PDA is used here as a theoretical companion to the CFG.  It is not a
separate recognition task: it accepts exactly the strings its grammar
generates, and the application checks that the two agree.

A PDA transition is written (state, read, pop, new_state, push):
  read  = input symbol consumed ("" means epsilon: read nothing)
  pop   = stack symbol removed  ("" means epsilon: pop nothing)
  push  = tuple of symbols pushed (first element becomes the new top)

Acceptance: the PDA is in an accepting state and the whole input is read.
The simulation is non-deterministic: it explores all configurations
(state, input position, stack) breadth-first.

Two machines are built with the same simulator:
  build_complementary_pda()  hand-designed push/pop machine for the
                             complementary grammar
  pda_from_cfg(grammar)      the general CFG -> PDA construction
                             (Sipser, 2013, Lemma 2.21)
"""

from collections import deque
from typing import Dict, List, Optional, Sequence, Set, Tuple

COMPLEMENT = {"A": "T", "T": "A", "G": "C", "C": "G"}
BOTTOM = "$"
DEFAULT_MAX_CONFIGURATIONS = 20_000
Transition = Tuple[str, str, str, str, Tuple[str, ...]]
Configuration = Tuple[str, int, Tuple[str, ...]]


class PDAExecutionLimitExceeded(RuntimeError):
    """Raised when PDA search reaches its configuration limit inconclusively."""

    def __init__(self, limit: int):
        self.limit = limit
        super().__init__(
            f"PDA search reached its limit of {limit} configurations; "
            "acceptance is inconclusive."
        )


class PDA:
    """A nondeterministic PDA simulated with breadth-first configuration search."""

    def __init__(self, name: str, states: Sequence[str],
                 input_alphabet: Sequence[str], stack_alphabet: Sequence[str],
                 transitions: Sequence[Transition], start: str,
                 accepting: Set[str],
                 max_configurations: int = DEFAULT_MAX_CONFIGURATIONS):
        if max_configurations < 1:
            raise ValueError("max_configurations must be at least 1")
        self.name = name
        self.states = list(states)
        self.input_alphabet = tuple(input_alphabet)
        self.stack_alphabet = tuple(stack_alphabet)
        self.transitions = list(transitions)
        self.start = start
        self.accepting = set(accepting)
        self.max_configurations = max_configurations
        self._by_state = {}
        for t in self.transitions:
            self._by_state.setdefault(t[0], []).append(t)

    def run(self, string: str,
            max_configurations: Optional[int] = None) -> Tuple[bool, List[dict]]:
        """Return (accepted, trace), or raise if the search limit is reached.

        trace is the list of configurations along one accepting computation
        (empty if the string is rejected). Each item is a dict with the
        state, the number of symbols read, the stack (top first) and the
        transition that produced it. A limit exception means the result is
        inconclusive, never rejected. Pass a positive override to tune work.
        """
        limit = (self.max_configurations if max_configurations is None
                 else max_configurations)
        if limit < 1:
            raise ValueError("max_configurations must be at least 1")
        n = len(string)
        first = (self.start, 0, ())
        parent = {first: None}
        queue = deque([first])
        explored = 0
        while queue:
            if explored >= limit:
                raise PDAExecutionLimitExceeded(limit)
            config = queue.popleft()
            explored += 1
            state, i, stack = config
            if state in self.accepting and i == n:
                return True, self._path(parent, config)
            for t in self._by_state.get(state, []):
                _, read, pop, new_state, push = t
                if read:
                    if i >= n or string[i] != read:
                        continue
                    new_i = i + 1
                else:
                    new_i = i
                if pop:
                    if not stack or stack[0] != pop:
                        continue
                    rest = stack[1:]
                else:
                    rest = stack
                new_stack = tuple(push) + rest
                # each input symbol on the stack still needs one unread symbol
                waiting = sum(1 for x in new_stack if x in self.input_alphabet)
                if waiting > n - new_i:
                    continue
                new_config = (new_state, new_i, new_stack)
                if new_config not in parent:
                    parent[new_config] = (config, t)
                    queue.append(new_config)
        return False, []

    def accepts(self, string: str,
                max_configurations: Optional[int] = None) -> bool:
        """Return membership, propagating an execution-limit exception if needed."""
        return self.run(string, max_configurations)[0]

    @staticmethod
    def _path(parent: Dict[Configuration, Optional[Tuple[Configuration, Transition]]],
              config: Configuration) -> List[dict]:
        path = []
        while config is not None:
            link = parent[config]
            state, i, stack = config
            path.append({"state": state, "read": i, "stack": stack,
                         "via": link[1] if link else None})
            config = link[0] if link else None
        path.reverse()
        return path

    # ---------------------------------------------------------------- display
    @staticmethod
    def format_transition(t: Transition) -> str:
        state, read, pop, new_state, push = t
        r = read or "eps"
        p = pop or "eps"
        q = ",".join(push) if push else "eps"
        return f"delta({state}, {r}, {p}) -> ({new_state}, {q})"

    def transition_list(self) -> str:
        return "\n".join("  " + self.format_transition(t) for t in self.transitions)

    def format_trace(self, string: str, trace: Sequence[dict]) -> str:
        lines = [f"{'Step':<5}{'State':<10}{'Read so far':<14}{'Stack (top first)'}"]
        for k, item in enumerate(trace):
            stack = " ".join(item["stack"]) if item["stack"] else "(empty)"
            read = string[:item["read"]] or "-"
            lines.append(f"{k:<5}{item['state']:<10}{read:<14}{stack}")
        return "\n".join(lines)

    def formal_definition(self) -> str:
        return "\n".join([
            f"{self.name}   P = (Q, Sigma, Gamma, delta, q0, F)",
            "  Q     = {" + ", ".join(self.states) + "}",
            "  Sigma = {" + ", ".join(self.input_alphabet) + "}",
            "  Gamma = {" + ", ".join(self.stack_alphabet) + "}",
            f"  q0    = {self.start}",
            "  F     = {" + ", ".join(sorted(self.accepting)) + "}",
            "  delta :",
            self.transition_list(),
        ])


def build_complementary_pda() -> PDA:
    """PDA for  S -> ASt | TSA | GSC | CSG | eps.

    The language is { w . complement(reverse(w)) }.
    Phase 1 (q_push): read the first half and push each symbol.
    Guess the middle (epsilon move).
    Phase 2 (q_pop): each symbol read must be the complement of the symbol
    on top of the stack, which is then removed.
    Accept when the stack is back to the bottom marker.
    """
    bases = ("A", "T", "G", "C")
    t = [("q_start", "", "", "q_push", (BOTTOM,))]
    for x in bases:
        t.append(("q_push", x, "", "q_push", (x,)))          # push first half
    t.append(("q_push", "", "", "q_pop", ()))                 # guess the middle
    for x in bases:
        t.append(("q_pop", x, COMPLEMENT[x], "q_pop", ()))    # match and pop
    t.append(("q_pop", "", BOTTOM, "q_accept", ()))           # stack is empty
    return PDA(
        name="PDA for the complementary grammar",
        states=["q_start", "q_push", "q_pop", "q_accept"],
        input_alphabet=bases,
        stack_alphabet=bases + (BOTTOM,),
        transitions=t,
        start="q_start",
        accepting={"q_accept"},
    )


def pda_from_cfg(grammar) -> PDA:
    """General CFG -> PDA construction (Sipser, 2013, Lemma 2.21).

    The stack holds the part of the derivation still to be done.
      * put S on top of the bottom marker
      * variable A on top: replace it with the right side of some rule
      * terminal a on top: it must equal the next input symbol; pop it
      * bottom marker on top: accept
    """
    terminals = sorted(grammar.terminals)
    variables = sorted(grammar.variables)
    t = [("q_start", "", "", "q_loop", (grammar.start, BOTTOM))]
    for variable in variables:
        for rhs in grammar.productions[variable]:
            t.append(("q_loop", "", variable, "q_loop", tuple(rhs)))
    for a in terminals:
        t.append(("q_loop", a, a, "q_loop", ()))
    t.append(("q_loop", "", BOTTOM, "q_accept", ()))
    return PDA(
        name=f"PDA built from: {grammar.name}",
        states=["q_start", "q_loop", "q_accept"],
        input_alphabet=terminals,
        stack_alphabet=terminals + variables + [BOTTOM],
        transitions=t,
        start="q_start",
        accepting={"q_accept"},
    )
