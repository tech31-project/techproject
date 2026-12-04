"""Graphviz DOT and HTML visual builders for all automata and grammar labs."""

from collections import defaultdict
from html import escape
from typing import Dict, Iterable, List, Optional, Sequence, Set, Tuple

INK = "#0F1F2E"
TEAL = "#0E6B66"
TEAL_DEEP = "#0A3F46"
TEAL_FILL = "#E6F2F0"
AMBER = "#C98A2B"
AMBER_FILL = "#FDF4E3"
BORDER_MUTED = "#94A3A0"
FONT = "Inter,Arial,sans-serif"

NUCLEOTIDE_COLORS = {
    "A": ("#C8553D", "#FCECE8"),
    "T": ("#B9822A", "#FDF4E3"),
    "G": ("#2F6F8F", "#E8F2F7"),
    "C": ("#5C8A45", "#EDF5E8"),
}


def _dot_escape(text: str) -> str:
    return text.replace("\\", "\\\\").replace('"', '\\"')


def _graph_header(rankdir: str = "LR") -> List[str]:
    return [
        "digraph G {",
        f'  rankdir={rankdir};',
        '  bgcolor="white";',
        '  pad="0.25";',
        '  nodesep="0.45";',
        '  ranksep="0.55";',
        f'  graph [fontname="{FONT}", fontsize=12];',
        f'  node [fontname="{FONT}", fontsize=12, fontcolor="{INK}", color="{BORDER_MUTED}", penwidth=1.5, style="filled", fillcolor="white"];',
        f'  edge [fontname="{FONT}", fontsize=11, fontcolor="{INK}", color="{INK}", penwidth=1.5, arrowsize=0.8];',
    ]


def dfa_dot(
    dfa,
    visited_states: Iterable[int] = (),
    current_state: Optional[int] = None,
    used_edges: Iterable[Tuple[int, int]] = (),
    max_states: int = 18,
) -> Tuple[str, bool]:
    """Build a Graphviz DOT string for a DFA. Returns (dot, was_capped)."""
    visited = set(visited_states)
    used = set(used_edges)
    states = dfa.states[:max_states]
    capped = len(dfa.states) > max_states
    visible_set = set(states)

    lines = _graph_header("LR")
    lines.append('  __start [shape=point, width=0.01, height=0.01, label="", style=invis];')

    for s in states:
        shape = "doublecircle" if s in dfa.accepting else "circle"
        fill = "white"
        border = BORDER_MUTED
        penwidth = "1.5"
        if s == current_state:
            fill = AMBER_FILL
            border = AMBER
            penwidth = "2.5"
        elif s in visited:
            fill = TEAL_FILL
            border = TEAL
            penwidth = "2.0"
        elif s in dfa.accepting:
            border = TEAL_DEEP
        lines.append(
            f'  q{s} [label="q{s}", shape={shape}, fillcolor="{fill}", color="{border}", penwidth={penwidth}];'
        )

    lines.append(f'  __start -> q{dfa.start} [color="{TEAL}", penwidth=1.8];')

    grouped: Dict[Tuple[int, int], List[str]] = defaultdict(list)
    for (src, sym), dst in sorted(dfa.delta.items()):
        if src in visible_set and dst in visible_set:
            grouped[(src, dst)].append(sym)

    for (src, dst), syms in grouped.items():
        label = ",".join(syms)
        is_used = (src, dst) in used
        color = TEAL if is_used else INK
        pw = "2.8" if is_used else "1.4"
        lines.append(
            f'  q{src} -> q{dst} [label="{_dot_escape(label)}", color="{color}", penwidth={pw}];'
        )

    lines.append("}")
    return "\n".join(lines), capped


def nfa_dot(
    nfa,
    active_states: Iterable[int] = (),
    epsilon_transitions: Optional[Dict[int, Set[int]]] = None,
    max_states: int = 24,
) -> Tuple[str, bool]:
    """Build a Graphviz DOT string for an NFA. Returns (dot, was_capped)."""
    active = set(active_states)
    states = nfa.states[:max_states]
    capped = len(nfa.states) > max_states
    visible_set = set(states)

    lines = _graph_header("LR")
    lines.append('  __start [shape=point, width=0.01, height=0.01, label="", style=invis];')

    for s in states:
        shape = "doublecircle" if s in nfa.accepting else "circle"
        label = nfa.labels[s]
        if s in active:
            fill, border, pw = AMBER_FILL, AMBER, "2.5"
        elif s in nfa.accepting:
            fill, border, pw = TEAL_FILL, TEAL, "1.8"
        else:
            fill, border, pw = "white", BORDER_MUTED, "1.5"
        lines.append(
            f'  s{s} [label="{_dot_escape(label)}", shape={shape}, fillcolor="{fill}", color="{border}", penwidth={pw}];'
        )

    lines.append(f'  __start -> s{nfa.start} [color="{TEAL}", penwidth=1.8];')

    grouped: Dict[Tuple[int, int], List[str]] = defaultdict(list)
    for (src, sym), targets in sorted(nfa.delta.items()):
        if src not in visible_set:
            continue
        for dst in sorted(targets):
            if dst in visible_set:
                grouped[(src, dst)].append(sym)

    for (src, dst), syms in grouped.items():
        label = ",".join(syms)
        is_active_edge = src in active or dst in active
        color = TEAL if is_active_edge else INK
        pw = "2.2" if is_active_edge else "1.4"
        lines.append(
            f'  s{src} -> s{dst} [label="{_dot_escape(label)}", color="{color}", penwidth={pw}];'
        )

    if epsilon_transitions:
        for src, targets in sorted(epsilon_transitions.items()):
            if src not in visible_set:
                continue
            for dst in sorted(targets):
                if dst in visible_set:
                    lines.append(
                        f'  s{src} -> s{dst} [label="ε", style=dashed, color="{TEAL_DEEP}", penwidth=1.5];'
                    )

    lines.append("}")
    return "\n".join(lines), capped


def regex_nfa_dot(thompson_nfa, max_states: int = 30) -> Tuple[str, bool]:
    """Build a Graphviz DOT string for a Thompson-construction epsilon-NFA."""
    states = thompson_nfa.states[:max_states]
    capped = len(thompson_nfa.states) > max_states
    visible = set(states)

    lines = _graph_header("LR")
    lines.append('  __start [shape=point, width=0.01, height=0.01, label="", style=invis];')

    for s in states:
        is_accept = s == thompson_nfa.accept
        shape = "doublecircle" if is_accept else "circle"
        fill = AMBER_FILL if is_accept else ("#E6F2F0" if s == thompson_nfa.start else "white")
        border = AMBER if is_accept else (TEAL if s == thompson_nfa.start else BORDER_MUTED)
        lines.append(
            f'  s{s} [label="q{s}", shape={shape}, fillcolor="{fill}", color="{border}", penwidth=1.7];'
        )

    lines.append(f'  __start -> s{thompson_nfa.start} [color="{TEAL}", penwidth=1.8];')

    for src, dst, label in thompson_nfa.symbol_edges:
        if src in visible and dst in visible:
            lines.append(
                f'  s{src} -> s{dst} [label="{_dot_escape(label)}", color="{INK}", penwidth=1.5];'
            )

    for src, dst in thompson_nfa.epsilon_edges:
        if src in visible and dst in visible:
            lines.append(
                f'  s{src} -> s{dst} [label="ε", style=dashed, color="{TEAL}", penwidth=1.4];'
            )

    lines.append("}")
    return "\n".join(lines), capped


def turing_dot(
    tm,
    current_state: Optional[str] = None,
    last_edge: Optional[Tuple[str, str]] = None,
    max_states: int = 12,
) -> Tuple[str, bool]:
    """Build a Graphviz DOT string for a Turing Machine."""
    all_states = [f"q{s}" for s in tm.dfa.states] + [tm.accept_state, tm.reject_state]
    core_states = [f"q{s}" for s in tm.dfa.states[:max_states]]
    capped = len(tm.dfa.states) > max_states
    visible_states = core_states + [tm.accept_state, tm.reject_state]
    visible_set = set(visible_states)

    lines = _graph_header("LR")
    lines.append('  __start [shape=point, width=0.01, height=0.01, label="", style=invis];')

    for st_name in visible_states:
        shape = "doublecircle" if st_name == tm.accept_state else "circle"
        if st_name == current_state:
            fill, border, pw = AMBER_FILL, AMBER, "2.6"
        elif st_name == tm.accept_state:
            fill, border, pw = TEAL_FILL, TEAL, "1.8"
        elif st_name == tm.reject_state:
            fill, border, pw = "#FCECE8", "#C8553D", "1.6"
        else:
            fill, border, pw = "white", BORDER_MUTED, "1.5"
        lines.append(
            f'  "{_dot_escape(st_name)}" [label="{_dot_escape(st_name)}", shape={shape}, fillcolor="{fill}", color="{border}", penwidth={pw}];'
        )

    lines.append(f'  __start -> "{tm.start_state}" [color="{TEAL}", penwidth=1.8];')

    grouped: Dict[Tuple[str, str], List[str]] = defaultdict(list)
    for (src, _sym), (_s, read, dst, write, move) in sorted(tm.transitions.items()):
        if src in visible_set and dst in visible_set:
            grouped[(src, dst)].append(f"{read} -> {write}, {move}")

    for (src, dst), labels in grouped.items():
        # Keep edge labels compact when many symbols share the same edge
        label = "\\n".join(labels)
        is_last = last_edge == (src, dst)
        color = TEAL if is_last else INK
        pw = "2.8" if is_last else "1.4"
        lines.append(
            f'  "{_dot_escape(src)}" -> "{_dot_escape(dst)}" [label="{_dot_escape(label)}", color="{color}", penwidth={pw}];'
        )

    lines.append("}")
    return "\n".join(lines), capped


def turing_tape_html(tape_str: str, head: int, window: int = 15) -> str:
    """Render a centered ~15-cell window of the TM tape with a teal head arrow."""
    half = window // 2
    start = max(0, head - half)
    end = start + window
    if end > len(tape_str):
        tape_padded = tape_str + "□" * (end - len(tape_str))
    else:
        tape_padded = tape_str

    cells = []
    for idx in range(start, end):
        ch = tape_padded[idx] if idx < len(tape_padded) else "□"
        is_head = idx == head
        arrow = '<div style="color:#0E6B66;font-weight:700;font-size:14px;line-height:1;margin-bottom:2px;">▼</div>' if is_head else '<div style="height:16px;"></div>'
        bg = "#E6F2F0" if is_head else "#FFFFFF"
        border = "2px solid #0E6B66" if is_head else "1px solid #C6D3CF"
        fw = "700" if is_head else "500"
        cells.append(
            f'<div style="display:flex;flex-direction:column;align-items:center;min-width:34px;">'
            f'{arrow}'
            f'<div style="width:34px;height:36px;display:flex;align-items:center;justify-content:center;'
            f'background:{bg};border:{border};border-radius:6px;font-family:IBM Plex Mono,Consolas,monospace;'
            f'font-size:15px;font-weight:{fw};color:#0F1F2E;">{escape(ch)}</div>'
            f'<div style="font-size:10px;color:#3E5560;margin-top:2px;">{idx}</div>'
            f'</div>'
        )
    return (
        '<div style="overflow-x:auto;padding:8px 4px;background:#FFFFFF;border:1px solid #D5DEDC;'
        'border-radius:10px;display:flex;gap:6px;align-items:flex-end;">'
        + "".join(cells)
        + "</div>"
    )


def format_tape_window(tape_str: str, head: int, radius: int = 6) -> str:
    """Short inline tape window around the head for the TM trace table."""
    start = max(0, head - radius)
    end = min(len(tape_str), head + radius + 1)
    parts = []
    if start > 0:
        parts.append("…")
    for idx in range(start, end):
        ch = tape_str[idx]
        parts.append(f"[{ch}]" if idx == head else ch)
    if end < len(tape_str):
        parts.append("…")
    return "".join(parts)


def cfg_parse_tree_dot(grammar, sequence: str, max_nodes: int = 80) -> Tuple[Optional[str], bool]:
    """Build a Graphviz DOT parse tree from a CFG leftmost derivation."""
    rules = grammar.derive(sequence)
    if rules is None:
        return None, False

    node_counter = 0

    def new_id() -> str:
        nonlocal node_counter
        nid = f"n{node_counter}"
        node_counter += 1
        return nid

    root_id = new_id()
    nodes: List[Tuple[str, str, str]] = [(root_id, grammar.start, "var")]
    edges: List[Tuple[str, str]] = []
    frontier: List[Tuple[str, str]] = [(root_id, grammar.start)]

    for var, rhs in rules:
        idx = next(k for k, (_, sym) in enumerate(frontier) if sym in grammar.variables)
        parent_id, _ = frontier[idx]
        if not rhs:
            eps_id = new_id()
            nodes.append((eps_id, "ε", "eps"))
            edges.append((parent_id, eps_id))
            frontier = frontier[:idx] + frontier[idx + 1:]
        else:
            children = []
            for sym in rhs:
                cid = new_id()
                kind = "var" if sym in grammar.variables else "term"
                nodes.append((cid, sym, kind))
                edges.append((parent_id, cid))
                children.append((cid, sym))
            frontier = frontier[:idx] + children + frontier[idx + 1:]

    capped = len(nodes) > max_nodes
    if capped:
        nodes = nodes[:max_nodes]
        kept = {nid for nid, _, _ in nodes}
        edges = [(u, v) for u, v in edges if u in kept and v in kept]

    lines = _graph_header("TB")
    for nid, label, kind in nodes:
        if kind == "var":
            lines.append(
                f'  {nid} [label="{_dot_escape(label)}", shape=circle, fillcolor="{TEAL_FILL}", color="{TEAL}", penwidth=1.8];'
            )
        elif kind == "eps":
            lines.append(
                f'  {nid} [label="ε", shape=box, style="filled,rounded", fillcolor="#F3F6F5", color="{BORDER_MUTED}", penwidth=1.3];'
            )
        else:
            border, fill = NUCLEOTIDE_COLORS.get(label, (BORDER_MUTED, "white"))
            lines.append(
                f'  {nid} [label="{_dot_escape(label)}", shape=box, style="filled,rounded", fillcolor="{fill}", color="{border}", penwidth=2.0];'
            )

    for u, v in edges:
        lines.append(f'  {u} -> {v} [color="{INK}", penwidth=1.4];')

    lines.append("}")
    return "\n".join(lines), capped


def cfg_failure_reason(grammar, sequence: str) -> str:
    """Explain plainly why `sequence` is not generated by `grammar`."""
    bad = [ch for ch in sequence if ch not in grammar.terminals]
    if bad:
        return f"Contains symbol(s) outside the grammar terminals: {', '.join(sorted(set(bad)))}."
    if grammar.name.lower().startswith("complementary"):
        if len(sequence) % 2 == 1:
            return (
                f"Length is odd ({len(sequence)}). Every rule adds 2 matching bases "
                "(A..T, T..A, G..C, or C..G), so valid strings must have even length."
            )
        comp = {"A": "T", "T": "A", "G": "C", "C": "G"}
        n = len(sequence)
        for i in range(n // 2):
            left = sequence[i]
            right = sequence[n - 1 - i]
            if comp.get(left) != right:
                return (
                    f"Mismatch at positions {i + 1} and {n - i}: '{left}' pairs with "
                    f"'{comp.get(left, '?')}', but found '{right}'."
                )
    return "No sequence of grammar production rules can generate this entire string."


def pda_dot(
    pda,
    current_state: Optional[str] = None,
    last_edge: Optional[Tuple[str, str]] = None,
) -> str:
    """Build a Graphviz DOT string for a PDA."""
    lines = _graph_header("LR")
    lines.append('  __start [shape=point, width=0.01, height=0.01, label="", style=invis];')

    for st_name in pda.states:
        shape = "doublecircle" if st_name in pda.accepting else "circle"
        if st_name == current_state:
            fill, border, pw = AMBER_FILL, AMBER, "2.5"
        elif st_name in pda.accepting:
            fill, border, pw = TEAL_FILL, TEAL, "1.8"
        else:
            fill, border, pw = "white", BORDER_MUTED, "1.5"
        lines.append(
            f'  "{_dot_escape(st_name)}" [label="{_dot_escape(st_name)}", shape={shape}, fillcolor="{fill}", color="{border}", penwidth={pw}];'
        )

    lines.append(f'  __start -> "{_dot_escape(pda.start)}" [color="{TEAL}", penwidth=1.8];')

    grouped: Dict[Tuple[str, str], List[str]] = defaultdict(list)
    for src, read, pop, dst, push in pda.transitions:
        r = read or "ε"
        p = pop or "ε"
        q = "".join(push) if push else "ε"
        grouped[(src, dst)].append(f"{r}, {p} -> {q}")

    for (src, dst), labels in grouped.items():
        # If there are many transitions on a self-loop, summarize cleanly
        if len(labels) > 6:
            shown = labels[:5] + [f"... (+{len(labels) - 5} more)"]
        else:
            shown = labels
        label = "\\n".join(shown)
        is_last = last_edge == (src, dst)
        color = TEAL if is_last else INK
        pw = "2.6" if is_last else "1.4"
        lines.append(
            f'  "{_dot_escape(src)}" -> "{_dot_escape(dst)}" [label="{_dot_escape(label)}", color="{color}", penwidth={pw}];'
        )

    lines.append("}")
    return "\n".join(lines)


def pda_stack_html(stack: Sequence[str]) -> str:
    """Render a vertical stack diagram (top of stack at top)."""
    if not stack:
        return (
            '<div style="width:140px;padding:12px;border:1px dashed #81918e;border-radius:8px;'
            'background:#FFFFFF;text-align:center;color:#3E5560;font-size:13px;">Stack is empty</div>'
        )
    items = []
    for idx, sym in enumerate(stack):
        is_top = idx == 0
        bg = "#FDF4E3" if is_top else "#F3F6F5"
        border = "2px solid #C98A2B" if is_top else "1px solid #C6D3CF"
        tag = '<span style="font-size:10px;color:#8A5A10;margin-left:6px;">TOP</span>' if is_top else ""
        items.append(
            f'<div style="padding:6px 10px;background:{bg};border:{border};border-radius:6px;'
            f'font-family:IBM Plex Mono,Consolas,monospace;font-size:14px;font-weight:600;'
            f'color:#0F1F2E;text-align:center;">{escape(sym)}{tag}</div>'
        )
    return (
        '<div style="width:150px;padding:8px;border:1px solid #D5DEDC;border-radius:10px;'
        'background:#FFFFFF;display:flex;flex-direction:column;gap:4px;">'
        + "".join(items)
        + "</div>"
    )
