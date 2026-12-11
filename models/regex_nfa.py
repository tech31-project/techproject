"""Thompson construction: convert a DNA-friendly regex into an epsilon-NFA."""

from dataclasses import dataclass
import re
from typing import Dict, List, Optional, Set, Tuple

from .nfa import NFA


# Bounds that keep a short expression such as ((A{99}){99}){99} from exhausting memory.
MAX_REPEAT = 200
MAX_STATES = 400


class RegexSyntaxError(ValueError):
    """Raised when a regular expression cannot be parsed."""


@dataclass
class _Node:
    pass


@dataclass
class _Lit(_Node):
    label: str


@dataclass
class _Concat(_Node):
    parts: List[_Node]


@dataclass
class _Alt(_Node):
    options: List[_Node]


@dataclass
class _Repeat(_Node):
    node: _Node
    kind: str  # '*', '+', '?'


class _Parser:
    def __init__(self, expr: str) -> None:
        self.expr = expr
        self.pos = 0
        self.n = len(expr)

    def parse(self) -> _Node:
        if self.n == 0:
            raise RegexSyntaxError("The regular expression is empty.")
        node = self._parse_alt()
        if self.pos < self.n:
            raise RegexSyntaxError(
                f"Unexpected character {self.expr[self.pos]!r} at position {self.pos + 1}."
            )
        return node

    def _parse_alt(self) -> _Node:
        options = [self._parse_concat()]
        while self.pos < self.n and self.expr[self.pos] == "|":
            self.pos += 1
            options.append(self._parse_concat())
        if len(options) == 1:
            return options[0]
        return _Alt(options)

    def _parse_concat(self) -> _Node:
        parts: List[_Node] = []
        while self.pos < self.n and self.expr[self.pos] not in "|)":
            parts.append(self._parse_quantified())
        if not parts:
            raise RegexSyntaxError(
                f"Empty branch or group near position {self.pos + 1}."
            )
        if len(parts) == 1:
            return parts[0]
        return _Concat(parts)

    def _parse_quantified(self) -> _Node:
        atom = self._parse_atom()
        while self.pos < self.n and self.expr[self.pos] in "*+?{":
            ch = self.expr[self.pos]
            if ch in "*+?":
                self.pos += 1
                atom = _Repeat(atom, ch)
            elif ch == "{":
                atom = self._parse_brace_repeat(atom)
        return atom

    def _parse_brace_repeat(self, atom: _Node) -> _Node:
        start = self.pos
        end = self.expr.find("}", start + 1)
        if end == -1:
            raise RegexSyntaxError(f"Unclosed '{{' at position {start + 1}.")
        inner = self.expr[start + 1:end].strip()
        self.pos = end + 1
        if "," in inner:
            lo_s, hi_s = [p.strip() for p in inner.split(",", 1)]
            if not lo_s.isdigit() or (hi_s and not hi_s.isdigit()):
                raise RegexSyntaxError(f"Invalid quantifier '{{{inner}}}'.")
            lo = int(lo_s)
            hi = int(hi_s) if hi_s else None
            if max(lo, hi or 0) > MAX_REPEAT:
                raise RegexSyntaxError(f"Repeat counts are limited to {MAX_REPEAT}.")
            if hi is not None and hi < lo:
                raise RegexSyntaxError(f"Invalid range '{{{inner}}}' (max < min).")
            parts = [atom] * lo
            if hi is None:
                parts.append(_Repeat(atom, "*"))
            else:
                parts.extend(_Repeat(atom, "?") for _ in range(hi - lo))
            return _Concat(parts) if len(parts) > 1 else (parts[0] if parts else _Lit("ε"))
        if not inner.isdigit():
            raise RegexSyntaxError(f"Invalid quantifier '{{{inner}}}'.")
        count = int(inner)
        if count > MAX_REPEAT:
            raise RegexSyntaxError(f"Repeat counts are limited to {MAX_REPEAT}.")
        if count == 0:
            return _Lit("ε")
        if count == 1:
            return atom
        return _Concat([atom] * count)

    def _parse_atom(self) -> _Node:
        if self.pos >= self.n:
            raise RegexSyntaxError("Unexpected end of regular expression.")
        ch = self.expr[self.pos]
        if ch in "*+?":
            raise RegexSyntaxError(
                f"Quantifier {ch!r} at position {self.pos + 1} has nothing before it."
            )
        if ch == "(":
            open_pos = self.pos
            self.pos += 1
            if self.pos < self.n and self.expr[self.pos : self.pos + 2] == "?:":
                self.pos += 2
            inner = self._parse_alt()
            if self.pos >= self.n or self.expr[self.pos] != ")":
                raise RegexSyntaxError(f"Unclosed '(' opened at position {open_pos + 1}.")
            self.pos += 1
            return inner
        if ch == "[":
            return self._parse_char_class()
        if ch == ".":
            self.pos += 1
            return _Lit("A,C,G,T")
        if ch == "\\":
            self.pos += 1
            if self.pos >= self.n:
                raise RegexSyntaxError("Trailing backslash '\\' at end of expression.")
            esc = self.expr[self.pos]
            self.pos += 1
            return _Lit(esc.upper() if esc.lower() in "atgc" else esc)
        self.pos += 1
        return _Lit(ch.upper() if ch.lower() in "atgc" else ch)

    def _parse_char_class(self) -> _Node:
        start = self.pos
        self.pos += 1
        negated = False
        if self.pos < self.n and self.expr[self.pos] == "^":
            negated = True
            self.pos += 1
        chars: List[str] = []
        while self.pos < self.n and self.expr[self.pos] != "]":
            c = self.expr[self.pos]
            chars.append(c.upper() if c.lower() in "atgc" else c)
            self.pos += 1
        if self.pos >= self.n or self.expr[self.pos] != "]":
            raise RegexSyntaxError(f"Unclosed '[' opened at position {start + 1}.")
        self.pos += 1
        if not chars:
            raise RegexSyntaxError(f"Empty character class '[]' at position {start + 1}.")
        if negated:
            excluded = set(chars)
            allowed = [b for b in ("A", "C", "G", "T") if b not in excluded]
            label = ",".join(allowed) if allowed else "∅"
        else:
            seen = []
            for c in chars:
                if c not in seen:
                    seen.append(c)
            label = ",".join(seen)
        return _Lit(label)


@dataclass
class ThompsonNFA:
    pattern: str
    states: List[int]
    start: int
    accept: int
    symbol_edges: List[Tuple[int, int, str]]
    epsilon_edges: List[Tuple[int, int]]


def regex_to_thompson_nfa(expression: str) -> ThompsonNFA:
    """Validate `expression` and build its Thompson epsilon-NFA."""
    expr = expression.strip()
    if not expr:
        raise RegexSyntaxError("The regular expression is empty.")
    try:
        re.compile(expr)
    except (re.error, OverflowError) as exc:
        raise RegexSyntaxError(f"Invalid regular expression: {exc}") from exc

    ast = _Parser(expr).parse()
    next_id = 0
    symbol_edges: List[Tuple[int, int, str]] = []
    epsilon_edges: List[Tuple[int, int]] = []

    def new_state() -> int:
        nonlocal next_id
        sid = next_id
        next_id += 1
        if next_id > MAX_STATES:
            raise RegexSyntaxError(f"This expression needs more than {MAX_STATES} states.")
        return sid

    def build(node: _Node) -> Tuple[int, int]:
        if isinstance(node, _Lit):
            s = new_state()
            t = new_state()
            if node.label == "ε":
                epsilon_edges.append((s, t))
            else:
                symbol_edges.append((s, t, node.label))
            return s, t

        if isinstance(node, _Concat):
            s0, t0 = build(node.parts[0])
            cur_end = t0
            for part in node.parts[1:]:
                ps, pt = build(part)
                epsilon_edges.append((cur_end, ps))
                cur_end = pt
            return s0, cur_end

        if isinstance(node, _Alt):
            s = new_state()
            t = new_state()
            for opt in node.options:
                os, ot = build(opt)
                epsilon_edges.append((s, os))
                epsilon_edges.append((ot, t))
            return s, t

        if isinstance(node, _Repeat):
            inner_s, inner_t = build(node.node)
            s = new_state()
            t = new_state()
            epsilon_edges.append((s, inner_s))
            epsilon_edges.append((inner_t, t))
            if node.kind in ("*", "?"):
                epsilon_edges.append((s, t))
            if node.kind in ("*", "+"):
                epsilon_edges.append((inner_t, inner_s))
            return s, t

        raise RegexSyntaxError("Unsupported regular expression construct.")

    start, accept = build(ast)
    return ThompsonNFA(
        pattern=expr,
        states=list(range(next_id)),
        start=start,
        accept=accept,
        symbol_edges=symbol_edges,
        epsilon_edges=epsilon_edges,
    )


def thompson_scan(nfa: ThompsonNFA, text: str) -> Tuple[List[dict], List[dict]]:
    """Search `text` with the epsilon-NFA itself, without Python's re engine.

    Returns (matches, trace). Matches are leftmost-longest and non-overlapping.
    The trace restarts the machine at every letter, so it shows every live path.
    """
    moves: Dict[int, List[Tuple[int, Set[str]]]] = {}
    for source, target, label in nfa.symbol_edges:
        symbols = set(label.split(","))
        if not symbols <= set("ATGC"):
            raise RegexSyntaxError(
                f"{label!r} is not supported. Use A, T, G, C with | * + ? . ( ) [ ] and {{n,m}}."
            )
        moves.setdefault(source, []).append((target, symbols))
    jumps: Dict[int, Set[int]] = {}
    for source, target in nfa.epsilon_edges:
        jumps.setdefault(source, set()).add(target)

    start = NFA.epsilon_closure({nfa.start}, jumps)

    def step(active: Set[int], symbol: str) -> Set[int]:
        reached = {t for s in active for t, symbols in moves.get(s, []) if symbol in symbols}
        return NFA.epsilon_closure(reached, jumps)

    matches, i = [], 0
    while i < len(text):
        active, end, j = start, None, i
        while j < len(text) and active:
            active = step(active, text[j])
            j += 1
            if nfa.accept in active:
                end = j
        if end is None:
            i += 1
        else:
            matches.append({"match": text[i:end], "start": i + 1, "end": end})
            i = end

    trace, active = [], start
    for symbol in text:
        before, reached = active, step(active, symbol)
        active = reached | start
        trace.append({"symbol": symbol, "before": before, "after": active,
                      "accepting": nfa.accept in reached})
    return matches, trace
