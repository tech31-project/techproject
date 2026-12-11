"""JSON views over the computational models, used by server.py and the copilot.

Each public function takes the decoded request body and returns plain data.
Bad input raises ValueError (ValidationError and RegexSyntaxError are subclasses).
"""

from models import (BASIC_DNA_GRAMMAR, COMPLEMENTARY_GRAMMAR, DFA, NFA, TuringMachine,
                    build_complementary_pda)
from models.diagrams import cfg_failure_reason
from models.mutations import analyze_mutations
from models.pda import COMPLEMENT
from models.regex_nfa import regex_to_thompson_nfa, thompson_scan
from models.sequence_analysis import analyze
from validators import ValidationError, clean_dna_input, clean_pattern, clean_patterns

# shortcut: alignment is pure-Python O(n*m); move it to compiled code before raising MAX_COMPARE.
MAX_ANALYZE, MAX_COMPARE, MAX_TRACE, MAX_STACK, MAX_PATTERN = 20_000, 1_000, 300, 60, 16


def _text(body, key):
    value = body.get(key, "")
    if not isinstance(value, str):
        raise ValidationError(f"'{key}' must be text.")
    return value


def _sequence(body, key="sequence", limit=MAX_ANALYZE, label="This tool"):
    try:
        sequence, notices = clean_dna_input(_text(body, key), allow_u=bool(body.get("allow_u")))
    except ValidationError as error:
        if key == "sequence":
            raise
        raise ValidationError(f"{key.capitalize()}: {error}") from None  # say which of the two boxes is wrong
    if len(sequence) > limit:
        raise ValidationError(
            f"{label} handles up to {limit:,} bases. This sequence has {len(sequence):,}.")
    return sequence, notices


# ------------------------------------------------------------------ analysis
def analyze_view(body):
    sequence, notices = _sequence(body, label="Sequence analysis")
    data = analyze(sequence)
    n = data["length"]
    window = max(5, min(100, n // 8)) if n >= 10 else n
    step = max(1, (n - window) // 120)
    gc = []
    for i in range(0, n - window + 1, step):
        part = sequence[i:i + window]
        gc.append([i + 1, round(100 * (part.count("G") + part.count("C")) / window, 1)])
    return {
        "sequence": sequence, "notices": notices, "length": n, "counts": data["counts"],
        "gc": round(data["GC %"], 1), "at": round(data["AT %"], 1),
        "complement": data["complement"], "reverse_complement": data["reverse_complement"],
        "purines": data["counts"]["A"] + data["counts"]["G"],
        "codons": NFA(["ATG", "TAA", "TAG", "TGA"]).find_all(sequence),
        "gc_window": window, "gc_track": gc,
    }


EFFECTS = {
    "Silent": "The codon changes but still encodes the same amino acid.",
    "Missense": "The codon now encodes a different amino acid.",
    "Nonsense": "The codon becomes a stop signal, so the predicted protein ends early.",
    "Frameshift": "The length change is not a multiple of three, so later codons are read in a different frame.",
    "After frameshift": "The reading frame has already shifted, so this codon is not comparable one to one.",
    "In-frame insertion": "Whole codons are added, so the reading frame is kept.",
    "In-frame deletion": "Whole codons are removed, so the reading frame is kept.",
    "Partial codon": "The sequence ends before this codon is complete.",
}


def _explain(edit):
    ref, sample = edit["Reference"], edit["Sample"]
    if edit["Type"] == "Substitution":
        text = (f"Reference position {edit['Ref pos']} reads {ref}; the sample reads {sample}. "
                "One letter is replaced and the length stays the same.")
    elif edit["Type"] == "Insertion":
        text = (f"The sample has an extra {sample} at its position {edit['Sample pos']}, "
                f"after reference position {edit['Ref pos']}.")
    else:
        text = f"The {ref} at reference position {edit['Ref pos']} is missing from the sample."
    effect = EFFECTS.get(edit["Protein effect"])
    if edit["Codon change"] != "-":
        text += f" Codon change: {edit['Codon change']}."
    return text + (f" {effect}" if effect else "")


def compare_view(body):
    reference, n1 = _sequence(body, "reference", MAX_COMPARE, "Comparison")
    sample, n2 = _sequence(body, "sample", MAX_COMPARE, "Comparison")
    result = analyze_mutations(reference, sample)
    a, b = result["ref_aligned"], result["sam_aligned"]
    columns = [i for i, (x, y) in enumerate(zip(a, b)) if x != y]
    edits = [{"column": c, "type": e["Type"], "ref_pos": e["Ref pos"], "sample_pos": e["Sample pos"],
              "reference": e["Reference"], "sample": e["Sample"], "effect": e["Protein effect"],
              "codon": e["Codon change"], "text": _explain(e)}
             for c, e in zip(columns, result["edits"])]
    return {"reference": reference, "sample": sample, "notices": n1 + n2,
            "ref_aligned": a, "sam_aligned": b, "edits": edits, "counts": result["counts"],
            "identity": round(100 * (len(a) - len(edits)) / len(a), 1),
            "coding": result["in_frame"], "frameshift": result["frameshift"]}


# -------------------------------------------------------------------- models
def _node(id, label, x, y, **flags):
    return {"id": id, "label": label, "x": x, "y": y, **flags}


def _edges(triples):
    """Merge (from, to, label) triples that share endpoints into one labelled edge."""
    merged = {}
    for source, target, label in triples:
        labels = merged.setdefault((source, target), [])
        if label not in labels:
            labels.append(label)
    return [{"from": s, "to": t, "label": ",".join(ls)} for (s, t), ls in merged.items()]


def _at(positions):
    return ("position " if len(positions) == 1 else "positions ") + ", ".join(map(str, positions))


def _pattern(body):
    pattern = clean_pattern(_text(body, "pattern"))
    if len(pattern) > MAX_PATTERN:
        raise ValidationError(f"Patterns are limited to {MAX_PATTERN} letters.")
    return pattern


def _dfa(body, sequence):
    pattern = _pattern(body)
    m = DFA(pattern)
    positions, trace = m.run(sequence)
    steps = [{"nodes": ["q0"], "edges": [], "pos": -1, "text": "Start in q0. Nothing has been matched."}]
    for t in trace:
        s, d = f"q{t['from']}", f"q{t['to']}"
        letter, kept = t["symbol"], pattern[:t["to"]]
        move = (f"Read {letter}: stays in {s}, a normal self-loop." if s == d
                else f"Read {letter}: moves from {s} to {d}.")
        if t["match"]:
            text = f"{move} This is the accepting state: {pattern} ends here."
        elif t["to"] > t["from"]:
            text = f"{move} {t['to']} of {m.m} letters matched; the next one needed is {pattern[t['to']]}."
        elif t["to"]:
            text = f"{move} The last letters read, {kept}, can still begin {pattern}; next needed is {pattern[t['to']]}."
        else:
            why = (f"{pattern} starts with {pattern[0]}, so {letter} begins nothing" if t["from"] == 0
                   else f"{letter} breaks the partial match" if t["from"] < m.m
                   else f"That match is already recorded, and {letter} cannot begin another")
            text = f"{move} {why}." + (" The next letter is a fresh try." if t["step"] < len(trace) else "")
        steps.append({"nodes": [d], "edges": [[s, d]], "pos": t["step"] - 1, "hit": t["match"], "text": text})
    steps[-1]["text"] += (f" The input is finished. Accepted: {pattern} was found at {_at(positions)}." if positions
                          else " The input is finished. Rejected: the accepting state was never reached.")
    return {
        "nodes": [_node(f"q{q}", f"q{q}", q, 0, accept=q in m.accepting, start=q == 0) for q in m.states],
        "edges": _edges((f"q{s}", f"q{t}", c) for (s, c), t in m.delta.items()),
        "steps": steps, "accepted": bool(positions), "marks": [[p - 1, p - 1 + m.m] for p in positions],
        "result": f"{pattern} found at {_at(positions)}." if positions else f"{pattern} does not occur.",
        "why": (f"The machine read {len(sequence)} letters once and made one move per letter. "
                f"Being in state qk means the last k letters match the first k letters of {pattern}, "
                "so it never has to look back. Every state has a move for all four letters, so no transition is missing."),
    }


def _nfa(body, sequence):
    patterns = clean_patterns(_text(body, "pattern"))
    if len(patterns) > 6 or any(len(p) > MAX_PATTERN for p in patterns):
        raise ValidationError(f"Use up to 6 patterns of at most {MAX_PATTERN} letters.")
    m = NFA(patterns)
    matches, trace = m.run(sequence)
    name = m.labels
    nodes = [_node("q0", "q0", 0, (len(patterns) - 1) / 2, start=True)]
    for s in m.states[1:]:
        k, j = name[s][1:].split("_")
        nodes.append(_node(name[s], name[s].replace("_", "."), int(j), int(k) - 1, accept=s in m.accepting))
    steps = [{"nodes": ["q0"], "edges": [], "pos": -1, "text": "Start with one active state, q0."}]
    for t in trace:
        used = [[name[s], name[d]] for s in sorted(t["before"])
                for d in sorted(m.delta.get((s, t["symbol"]), ()))]
        text = f"Read {t['symbol']}: active states {m.label_set(t['after']).replace('_', '.')}."
        if t["found"]:
            text += " Match: " + ", ".join(f"{p} from position {s}" for p, s in t["found"]) + "."
        steps.append({"nodes": [name[s] for s in sorted(t["after"])], "edges": used,
                      "pos": t["step"] - 1, "hit": bool(t["found"]), "text": text})
    found = {p: v for p, v in matches.items() if v}
    most = max(len(s["nodes"]) for s in steps)
    return {
        "nodes": nodes,
        "edges": _edges((name[s], name[d], c) for (s, c), ds in m.delta.items() for d in sorted(ds)),
        "steps": steps, "accepted": bool(found),
        "marks": sorted([p - 1, p - 1 + len(k)] for k, v in found.items() for p in v),
        "result": ("; ".join(f"{p} at {_at(v)}" for p, v in found.items()) + ".") if found
                  else "None of the patterns occur.",
        "why": (f"At most {most} states were active at once. q0 stays active on every letter, "
                "so a new attempt can begin anywhere while earlier attempts continue."),
    }


def _regex(body, sequence):
    expression = _text(body, "pattern").strip()
    if len(expression) > 60:
        raise ValidationError("Expressions are limited to 60 characters.")
    m = regex_to_thompson_nfa(expression)
    matches, trace = thompson_scan(m, sequence)
    # Column = distance from the start state, row = order of discovery in that column.
    links = list(m.symbol_edges) + [(a, b, "ε") for a, b in m.epsilon_edges]
    depth, queue = {m.start: 0}, [m.start]
    for state in queue:
        for a, b, _ in links:
            if a == state and b not in depth:
                depth[b] = depth[a] + 1
                queue.append(b)
    columns = {}
    for state in queue:
        columns.setdefault(depth[state], []).append(state)
    nodes = [_node(str(s), str(s), d, i - (len(col) - 1) / 2, start=s == m.start, accept=s == m.accept)
             for d, col in columns.items() for i, s in enumerate(col)]
    steps = [{"nodes": [str(s) for s in sorted(trace[0]["before"])], "edges": [], "pos": -1,
              "text": "Follow every ε edge from the start without reading anything."}]
    for i, t in enumerate(trace):
        used = [[str(a), str(b)] for a, b, label in m.symbol_edges
                if a in t["before"] and t["symbol"] in label.split(",")]
        text = f"Read {t['symbol']}: {len(t['after'])} states active."
        if t["accepting"]:
            text += " The accepting state is reached."
        steps.append({"nodes": [str(s) for s in sorted(t["after"])], "edges": used, "pos": i,
                      "hit": t["accepting"], "text": text})
    listed = ", ".join(f"{x['match']} at {x['start']}" for x in matches[:12])
    return {
        "nodes": nodes, "edges": _edges((str(a), str(b), c) for a, b, c in links), "steps": steps, "accepted": bool(matches),
        "marks": [[x["start"] - 1, x["end"]] for x in matches],
        "result": (f"{len(matches)} match{'' if len(matches) == 1 else 'es'}: {listed}"
                   + (", and more." if len(matches) > 12 else ".")) if matches else "No match.",
        "why": (f"The expression was compiled into an NFA with {len(m.states)} states (Thompson's construction), "
                "and that machine ran the search. The list shows leftmost, longest matches that do not overlap; "
                "the animation also shows shorter matches on the way."),
    }


def _turing(body, sequence):
    pattern = _pattern(body)
    m = TuringMachine(pattern)
    accepted, history = m.run(sequence)
    size = m.dfa.m
    steps = [{"nodes": ["q0"], "edges": [], "head": 0, "tape": history[0]["tape"],
              "text": "The input is on the tape. The head is on the first cell, in state q0."}]
    for h in history:
        moved = "move right" if h["move"] == "R" else "halt"
        steps.append({"nodes": [h["next_state"]], "edges": [[h["state"], h["next_state"]]], "tape": h["tape"],
                      "head": h["head"] + (h["move"] == "R"), "hit": h["next_state"] == "ACCEPT",
                      "text": f"In {h['state']} read {h['read']}, write {h['write']}, {moved}. "
                              f"Next state {h['next_state']}."})
    nodes = [_node(f"q{q}", f"q{q}", q, 0, start=q == 0) for q in m.dfa.states]
    nodes += [_node("ACCEPT", "accept", size + 1, 0, accept=True), _node("REJECT", "reject", size / 2, 2)]
    return {
        "nodes": nodes,
        "edges": _edges((s, t[2], "any" if s == f"q{size}" else c) for (s, c), t in m.transitions.items()),
        "steps": steps, "accepted": accepted, "marks": [],
        "result": (f"Accepted: the tape contains {pattern}." if accepted
                   else f"Rejected: the tape does not contain {pattern}."),
        "why": (f"It halted after {len(history)} transitions. This machine writes back every symbol it reads and only "
                "moves right, so it uses no more power than the DFA. A Turing machine may also rewrite its tape and "
                "move left, which is what makes it more general."),
    }


def _cfg(body, sequence):
    basic = body.get("grammar") == "basic"
    grammar = BASIC_DNA_GRAMMAR if basic else COMPLEMENTARY_GRAMMAR
    rules = grammar.derive(sequence)
    out = {"rules": grammar.rules_text().strip(), "marks": [], "accepted": rules is not None}
    if rules is None:
        return {**out, "nodes": [], "edges": [], "steps": [],
                "result": "Rejected: this grammar cannot generate the whole sequence.",
                "why": cfg_failure_reason(grammar, sequence)}
    nodes, edges = [_node("S0", "S", 0, 0, start=True)], []
    forms = grammar.derivation_steps(sequence)
    steps = [{"nodes": ["S0"], "edges": [], "form": forms[0], "text": "Begin with the start symbol S."}]
    for k, (_, rhs) in enumerate(rules):
        x, active, seen = (k if basic else 0), [], False
        for symbol in rhs or ("ε",):
            if symbol == "S":
                seen, node = True, _node(f"S{k + 1}", "S", x + 1 if basic else 0, k + 1)
            else:
                dx = 0 if basic or not rhs else (1 if seen else -1)
                node = _node(f"{k}{'r' if seen else 'l'}", symbol, x + dx, k + 1, leaf=True)
            nodes.append(node)
            edges.append({"from": f"S{k}", "to": node["id"], "label": ""})
            active.append(node["id"])
        steps.append({"nodes": active, "edges": [[f"S{k}", a] for a in active], "form": forms[k + 1],
                      "text": f"Apply S → {' '.join(rhs) or 'ε'}."})
    return {**out, "tree": True, "nodes": nodes, "edges": edges, "steps": steps,
            "result": f"Accepted: derived in {len(rules)} rule applications.",
            "why": ("Every letter needed one rule. This grammar generates any DNA string, so it accepts everything."
                    if basic else "Each rule adds a base on the left and its complement on the right, so pairs nest "
                    "from the outside in. The tree shows that nesting.")}


def _failed_branch(sequence):
    """Replay the branch that guesses the exact middle, up to the letter where it gets stuck."""
    half = len(sequence) // 2
    trace = [{"state": "q_start", "read": 0, "stack": ()}]
    trace += [{"state": "q_push", "read": i, "stack": tuple(reversed(sequence[:i])) + ("$",)}
              for i in range(half + 1)]
    stack = trace[-1]["stack"]
    trace.append({"state": "q_pop", "read": half, "stack": stack})
    for i in range(half, len(sequence)):
        if stack[0] != COMPLEMENT[sequence[i]]:
            top = "the bottom marker" if stack[0] == "$" else stack[0]
            return trace, (f"Letter {i + 1} is {sequence[i]}, but the top of the stack is {top}, "
                           "so nothing can be popped.")
        stack = stack[1:]
        trace.append({"state": "q_pop", "read": i + 1, "stack": stack})
    raise AssertionError("a branch that never fails should have been accepted")


def _pda(body, sequence):
    m = build_complementary_pda()
    accepted, trace = m.run(sequence)
    failure = ""
    if not accepted:
        trace, failure = _failed_branch(sequence)
    steps, previous = [], None
    for t in trace:
        if previous is None:
            text = "Start with an empty stack."
        elif t["state"] == "q_push":
            text = ("Push the bottom marker $." if t["read"] == 0
                    else f"Read {sequence[t['read'] - 1]} and push it.")
        elif t["state"] == "q_accept":
            text = "Only $ is left and the input is finished. Pop $ and accept."
        elif previous["state"] == "q_push":
            text = "Guess that this is the middle. Stop pushing."
        else:
            text = f"Read {sequence[t['read'] - 1]}. Its complement is on top, so pop it."
        steps.append({"nodes": [t["state"]], "edges": [[previous["state"], t["state"]]] if previous else [],
                      "stack": list(t["stack"]), "pos": t["read"] - 1, "text": text,
                      "hit": t["state"] == "q_accept"})
        previous = t
    if failure:
        steps[-1]["text"] += f" {failure} This branch fails."
    edges = [("q_start", "q_push", "push $"), ("q_push", "q_push", "read x, push x"),
             ("q_push", "q_pop", "ε (middle)"), ("q_pop", "q_pop", "read x, pop complement"),
             ("q_pop", "q_accept", "pop $")]
    return {
        "nodes": [_node(s, s[2:], i * 1.7, 0, start=i == 0, accept=s in m.accepting) for i, s in enumerate(m.states)],
        "edges": _edges(edges), "steps": steps, "accepted": accepted, "marks": [],
        "result": ("Accepted: the second half is the reverse complement of the first." if accepted
                   else "Rejected: no choice of middle empties the stack."),
        "why": ("The stack hands the first half back in reverse order, which is the order the second half needs. "
                "A finite automaton has no such memory." if accepted else
                f"The machine tried every possible middle. The animation replays the branch that splits the sequence "
                f"in half. {failure}"),
    }


_MODELS = {"dfa": (_dfa, MAX_TRACE), "nfa": (_nfa, MAX_TRACE), "regex": (_regex, MAX_TRACE),
           "tm": (_turing, MAX_TRACE), "cfg": (_cfg, MAX_STACK), "pda": (_pda, MAX_STACK)}


def model_view(body):
    kind = body.get("kind")
    if not isinstance(kind, str) or kind not in _MODELS:
        raise ValidationError("Unknown model.")
    run, limit = _MODELS[kind]
    sequence, notices = _sequence(body, limit=limit, label="This step-by-step view")
    return {"kind": kind, "sequence": sequence, "notices": notices, **run(body, sequence)}


# -------------------------------------------------------------------- report
DISCLAIMER = ("Educational and research-support output. It describes differences between text sequences. It is not a "
              "clinical test, does not assess disease risk, and must not be used for medical decisions.")


def report_view(body):
    out = ["# DNA Intelligence Lab report", "", f"> {DISCLAIMER}", ""]
    empty = len(out)
    if _text(body, "sequence").strip():
        a = analyze_view(body)
        out += ["## Sequence analysis", "", f"- Length: {a['length']} bases", f"- GC content: {a['gc']}%",
                f"- AT content: {a['at']}%", "", "| Base | Count | Share |", "|---|---|---|"]
        out += [f"| {b} | {c} | {100 * c / a['length']:.1f}% |" for b, c in a["counts"].items()]
        out += ["", "Start and stop codon triplets, in any reading frame:", ""]
        out += [f"- {k}: {', '.join(map(str, v)) or 'none'}" for k, v in a["codons"].items()]
        out += ["", "Sequence:", "", "```", a["sequence"], "```", "", "Reverse complement:", "", "```",
                a["reverse_complement"], "```", ""]
    if _text(body, "reference").strip() and _text(body, "sample").strip():
        c = compare_view(body)
        marks = "".join("|" if x == y else " " if "-" in (x, y) else "x"
                        for x, y in zip(c["ref_aligned"], c["sam_aligned"]))
        out += ["## Sequence comparison", "", "Method: Needleman-Wunsch global alignment with unit edit costs.", "",
                f"- Identity: {c['identity']}% of aligned columns"]
        out += [f"- {k}s: {v}" for k, v in c["counts"].items()] + ["", "```"]
        for i in range(0, len(marks), 60):
            out += [f"ref    {c['ref_aligned'][i:i + 60]}", f"       {marks[i:i + 60]}",
                    f"sample {c['sam_aligned'][i:i + 60]}", ""]
        out += ["```", ""]
        if c["edits"]:
            out += ["| # | Type | Ref pos | Ref | Sample | Explanation |", "|---|---|---|---|---|---|"]
            out += [f"| {i} | {e['type']} | {e['ref_pos']} | {e['reference']} | {e['sample']} | {e['text']} |"
                    for i, e in enumerate(c["edits"], 1)]
        else:
            out += ["The sequences are identical."]
        if c["coding"]:
            out += ["", "Both sequences start with ATG, so codon effects assume the reading frame begins at position 1."]
    if len(out) == empty:
        raise ValidationError("Run an analysis or a comparison first.")
    return {"markdown": "\n".join(out).rstrip() + "\n"}
