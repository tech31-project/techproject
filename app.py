"""Streamlit dashboard for the DNA Sequence Recognition Studio."""

from html import escape
import re
from typing import Dict, List, Tuple

import streamlit as st

from models import (
    BASIC_DNA_GRAMMAR,
    COMPLEMENTARY_GRAMMAR,
    DFA,
    NFA,
    PDAExecutionLimitExceeded,
    TuringMachine,
    build_complementary_pda,
    find_matches,
    pda_from_cfg,
)
from models.diagrams import (
    cfg_failure_reason,
    cfg_parse_tree_dot,
    dfa_dot,
    format_tape_window,
    nfa_dot,
    pda_dot,
    pda_stack_html,
    regex_nfa_dot,
    turing_dot,
    turing_tape_html,
)
from models.regex_nfa import RegexSyntaxError, regex_to_thompson_nfa
from models.sequence_analysis import analyze, compare
from overview_page import render_overview
from validators import ValidationError, clean_dna_input, clean_pattern, clean_patterns

st.set_page_config(
    page_title="DNA Sequence Recognition Studio",
    page_icon="D",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
<style>
:root{--ink:#0F1F2E;--ink-soft:#3E5560;--paper:#F3F6F5;--surface:#FFFFFF;--line:#D5DEDC;--primary:#0E6B66;--primary-deep:#0A3F46;--highlight:#C98A2B}
html,body{font-family:Inter,"Source Sans 3",Arial,sans-serif;color:var(--ink);background:var(--paper)}
.stApp{background:linear-gradient(180deg,#F3F6F5,#E6EEEC);color:var(--ink);font-size:16px;line-height:1.55}
.block-container{max-width:1240px;padding:32px 32px 48px;color:var(--ink)}
[data-testid="stHeader"]{background:var(--paper);color:var(--ink);border-bottom:1px solid var(--line)}
[data-testid="stHeader"] button,[data-testid="stHeader"] svg{color:var(--ink);fill:var(--ink)}
[data-testid="stToolbar"]{background:var(--paper);color:var(--ink)}
[data-testid="stToolbar"] button{color:var(--ink);background:var(--surface);border:1px solid var(--line)}
[data-testid="stSidebar"]{background:var(--surface);color:var(--ink);border-right:1px solid var(--line)}
[data-testid="stSidebar"] *{color:var(--ink)}
[data-testid="stSidebar"] [data-testid="stRadio"] label{background:var(--surface);color:var(--ink);border-radius:6px;padding:6px 8px}
[data-testid="stSidebar"] [data-testid="stRadio"] label:hover{background:#E6EEEC;color:var(--primary-deep)}
[data-testid="stSidebar"] [data-testid="stRadio"] input:checked+div{color:var(--primary-deep)}
[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p{color:var(--ink)}
.stMarkdown,.stMarkdown p,.stMarkdown li,.stMarkdown h1,.stMarkdown h2,.stMarkdown h3,.stSubheader,.stCaption{color:var(--ink)}
a,.stMarkdown a{color:var(--primary);text-decoration:underline;text-underline-offset:2px}
.hero{display:grid;grid-template-columns:1fr 250px;align-items:center;gap:16px;padding:24px 32px;border:1px solid var(--primary-deep);border-radius:12px;background:linear-gradient(135deg,#0A3F46 0%,#0E6B66 100%);margin-bottom:24px;color:#fff}
.hero h1{font-size:clamp(1.45rem,3vw,2rem);letter-spacing:-.025em;margin:0;color:#fff;font-weight:650}
.hero p{color:rgba(255,255,255,.9);margin:8px 0 0;font-size:1rem;max-width:65ch}
.helix{height:100px;position:relative;overflow:hidden;border-left:1px solid rgba(255,255,255,.6)}
.helix:before,.helix:after{content:"";position:absolute;top:-18px;left:40%;width:70px;height:135px;border:2px solid transparent;border-radius:50%;transform:rotate(28deg)}
.helix:before{border-left-color:#fff;border-right-color:#fff}.helix:after{border-left-color:#b7e4db;border-right-color:#b7e4db;transform:rotate(-28deg)}
[data-testid="stVerticalBlockBorderWrapper"],[data-testid="stMetric"]{background:var(--surface);color:var(--ink);border:1px solid var(--line);border-radius:12px;box-shadow:0 2px 8px rgba(15,31,46,.04)}
[data-testid="stMetric"] *{color:var(--ink)}
[data-testid="stWidgetLabel"],[data-testid="stWidgetLabel"] p,label{color:var(--ink)}
input,textarea,[data-baseweb="select"]>div,[data-baseweb="input"]>div{background:var(--surface);color:var(--ink);border:1px solid #81918e;border-radius:6px}
input::placeholder,textarea::placeholder{color:var(--ink-soft);opacity:1}
[data-testid="stFileUploaderDropzone"]{background:var(--surface);color:var(--ink);border:1px dashed #81918e}
[data-testid="stFileUploaderDropzone"] *{color:var(--ink)}
[data-testid="stFileUploaderDropzone"] button{background:var(--surface);color:var(--primary-deep);border:1px solid var(--primary)}
button,[role="button"],[role="combobox"],input,textarea,a{transition:border-color .15s ease,background-color .15s ease}
button[kind="primary"]{background:var(--primary);border:1px solid var(--primary);color:#fff;font-weight:650}
button[kind="primary"]:hover{background:var(--primary-deep);border-color:var(--primary-deep);color:#fff}
button:focus-visible,[role="button"]:focus-visible,input:focus-visible,textarea:focus-visible,[role="combobox"]:focus-visible,a:focus-visible{outline:3px solid var(--highlight);outline-offset:2px}
[data-testid="stDataFrame"],[data-testid="stTable"],table{background:var(--surface);color:var(--ink);border:1px solid var(--line)}
[data-testid="stDataFrame"] *{color:var(--ink)}
[data-testid="stTabs"] button{background:var(--surface);color:var(--ink);border-bottom:2px solid var(--line)}
[data-testid="stTabs"] button[aria-selected="true"]{color:var(--primary-deep);border-bottom-color:var(--primary)}
[data-testid="stExpander"]{background:var(--surface);color:var(--ink);border:1px solid var(--line)}
[data-testid="stExpander"] summary{color:var(--ink)}
[data-testid="stAlert"]{color:var(--ink);border:1px solid var(--line)}
[data-testid="stAlert"] p{color:var(--ink)}
code,pre,[data-testid="stCode"]{font-family:"IBM Plex Mono","JetBrains Mono",Consolas,monospace;color:var(--ink);background:var(--surface);border:1px solid var(--line)}
svg{max-width:100%;height:auto}
@media(max-width:700px){.block-container{padding:16px}.hero{grid-template-columns:1fr;padding:24px}.helix{display:none}}
@media(max-width:360px){.block-container{padding:12px}.hero{padding:16px}}
@media(prefers-reduced-motion:reduce){*,*::before,*::after{animation:none!important;scroll-behavior:auto!important;transition:none!important}}
</style>
<div class="hero"><div><h1>DNA Sequence Recognition Studio</h1>
<p>Explore DNA patterns through computational theory · Local research studio</p></div><div class="helix" aria-hidden="true"></div></div>
""",
    unsafe_allow_html=True,
)


@st.cache_data(show_spinner=False)
def _run_dfa(sequence: str, pattern: str):
    model = DFA(pattern)
    positions, trace = model.run(sequence)
    return model, positions, trace


@st.cache_data(show_spinner=False)
def _run_nfa(sequence: str, patterns: Tuple[str, ...]):
    model = NFA(patterns)
    matches, trace = model.run(sequence)
    return model, matches, trace


@st.cache_data(show_spinner=False)
def _run_regex(sequence: str, expression: str):
    thompson = regex_to_thompson_nfa(expression)
    matches = find_matches(sequence, expression)
    dot, capped = regex_nfa_dot(thompson)
    return thompson, matches, dot, capped


@st.cache_data(show_spinner=False)
def _run_tm(sequence: str, pattern: str):
    machine = TuringMachine(pattern)
    accepted, trace = machine.run(sequence)
    return machine, accepted, trace


@st.cache_data(show_spinner=False)
def _run_cfg(sequence: str, grammar_choice: str):
    if len(sequence) > 200:  # same limit as main.py; derivation text grows with length squared
        raise ValidationError("The grammar lab handles up to 200 bases.")
    grammar = COMPLEMENTARY_GRAMMAR if grammar_choice == "Complementary pairs" else BASIC_DNA_GRAMMAR
    accepted = grammar.accepts(sequence)
    steps = grammar.derivation_steps(sequence) if accepted else None
    tree_dot, capped = cfg_parse_tree_dot(grammar, sequence) if accepted else (None, False)
    reason = None if accepted else cfg_failure_reason(grammar, sequence)
    return grammar, accepted, steps, tree_dot, capped, reason


@st.cache_data(show_spinner=False)
def _run_pda(sequence: str, construction: str):
    machine = (
        build_complementary_pda()
        if construction == "Hand-designed complementary PDA"
        else pda_from_cfg(COMPLEMENTARY_GRAMMAR)
    )
    accepted, trace = machine.run(sequence)
    return machine, accepted, trace


def _highlight_regex_html(sequence: str, matches: List[dict]) -> str:
    """Highlight all regex match spans in amber on the cleaned DNA sequence."""
    matched_indices = set()
    for item in matches:
        start_idx, end_idx = item["span"]
        matched_indices.update(range(start_idx, end_idx))

    chunks = []
    for idx, ch in enumerate(sequence):
        if idx in matched_indices:
            chunks.append(
                f'<span style="background:#FDF4E3;border-bottom:2px solid #C98A2B;'
                f'color:#0F1F2E;font-weight:700;padding:1px 2px;border-radius:3px;">{escape(ch)}</span>'
            )
        else:
            chunks.append(f'<span style="color:#0F1F2E;">{escape(ch)}</span>')
    return (
        '<div style="font-family:IBM Plex Mono,Consolas,monospace;font-size:15px;'
        'letter-spacing:1px;word-break:break-all;background:#FFFFFF;padding:10px 12px;'
        'border:1px solid #D5DEDC;border-radius:8px;">'
        + "".join(chunks)
        + "</div>"
    )


def _how_to_read(line1: str, line2: str) -> None:
    st.caption(f"How to read this: {line1} {line2}")


def _show_cleaning_notices(notices: List[str]) -> None:
    if notices:
        st.info("Input cleaned: " + " ".join(notices))


st.sidebar.title("Studio Navigation")
section = st.sidebar.radio(
    "Choose a lab",
    [
        "Overview",
        "DNA Analysis",
        "Compare Sequences",
        "DFA",
        "NFA",
        "Regex",
        "Turing Machine",
        "CFG Workspace",
        "PDA Workspace",
        "About DNA",
        "Research & Limits",
    ],
)
st.sidebar.caption("Core concepts first · CFG and PDA preserved as additional labs")

if section == "Overview":
    render_overview()
elif section == "About DNA":
    st.subheader("The DNA alphabet")
    st.write(
        "A — Adenine · T — Thymine · G — Guanine · C — Cytosine. "
        "Inputs are normalized to uppercase, FASTA headers and whitespace are cleaned, "
        "and bases are validated before recognition."
    )
elif section == "Research & Limits":
    st.subheader("Research & Limits")
    st.write(
        "Formal pattern recognition can support educational exploration of sequence differences; "
        "this is not clinical testing."
    )
    st.write(
        "Mutation comparison here is a simple educational global alignment. It does not classify "
        "clinical variants or diagnose disease. Research applications include genomics, pathogen "
        "surveillance, evolution, and biotechnology."
    )
else:
    DESCRIPTIONS = {
        "DFA": "A deterministic finite automaton follows exactly one transition per input symbol.",
        "NFA": "A nondeterministic finite automaton tracks a set of possible states at the same time.",
        "Regex": "Regular-expression search compiles a compact pattern into an epsilon-NFA and highlights DNA matches.",
        "Turing Machine": "A deterministic single-tape machine reads and writes tape cells and moves its head using explicit transitions.",
        "CFG Workspace": "CFG checks whether the complete sequence can be derived from the selected grammar.",
        "PDA Workspace": "PDA explores stack configurations using push, pop, and epsilon transitions.",
        "DNA Analysis": "Composition statistics and reverse complements are calculated from the validated sequence.",
        "Compare Sequences": "Global edit alignment reports substitutions, insertions, and deletions.",
    }
    st.subheader(section)
    st.write(DESCRIPTIONS[section])

    raw = st.text_area("DNA sequence", value="ATGCGTTAA TAG", height=90, key=f"raw_{section}")
    uploaded = st.file_uploader("Or upload TXT / FASTA", type=["txt", "fa", "fasta"], key=f"up_{section}")
    if uploaded is not None:
        raw = uploaded.getvalue().decode("utf-8", errors="replace")

    allow_u = st.checkbox("Allow RNA 'U' (convert U -> T)", value=False, key=f"allow_u_{section}")

    pattern_input = ""
    grammar_choice = "Complementary pairs"
    pda_choice = "Hand-designed complementary PDA"
    reference_input = ""
    show_eps_example = False

    if section in ("DFA", "Turing Machine"):
        pattern_input = st.text_input("Pattern", "ATG", key=f"pat_{section}")
    elif section == "NFA":
        pattern_input = st.text_input("Patterns (comma or space separated)", "ATG, TAA, TAG", key="pat_nfa")
        show_eps_example = st.checkbox(
            "Show epsilon-closure teaching example",
            value=False,
            help="Adds an optional ε-shortcut edge from q0 to demonstrate epsilon closure.",
        )
    elif section == "Regex":
        pattern_input = st.text_input("Regular expression", "ATG|TAA|TAG", key="pat_regex")
    elif section == "CFG Workspace":
        grammar_choice = st.selectbox("Grammar", ["Complementary pairs", "All DNA strings"], key="cfg_gram")
    elif section == "PDA Workspace":
        pda_choice = st.selectbox(
            "PDA construction",
            ["Hand-designed complementary PDA", "General CFG-to-PDA"],
            key="pda_gram",
        )
    elif section == "Compare Sequences":
        reference_input = st.text_input("Reference sequence", "ATGCGTAC", key="ref_cmp")

    run_clicked = st.button("Run recognition", type="primary", use_container_width=True, key=f"run_{section}")
    if run_clicked:
        st.session_state[f"active_{section}"] = True

    if st.session_state.get(f"active_{section}", False):
        try:
            sequence, notices = clean_dna_input(raw, allow_u=allow_u)
            _show_cleaning_notices(notices)

            if section == "DNA Analysis":
                data = analyze(sequence)
                c1, c2 = st.columns(2)
                c1.metric("Length", data["length"])
                c2.metric("GC content", f'{data["GC %"]:.1f}%')
                st.bar_chart(data["counts"])
                st.json({k: v for k, v in data.items() if k != "sequence"})

            elif section == "Compare Sequences":
                ref_clean, ref_notices = clean_dna_input(reference_input, allow_u=allow_u)
                _show_cleaning_notices(ref_notices)
                edits = compare(ref_clean, sequence)
                if edits:
                    st.dataframe(edits, use_container_width=True)
                else:
                    st.info("No differences found between reference and sample.")
                csv_body = "type,reference_position,sample_position,reference,sample\n" + "\n".join(
                    f'{x["type"]},{x["reference_position"]},{x["sample_position"]},{x["reference"]},{x["sample"]}'
                    for x in edits
                )
                st.download_button("Download comparison CSV", csv_body, "comparison.csv")

            elif section == "DFA":
                pat = clean_pattern(pattern_input)
                model, positions, trace = _run_dfa(sequence, pat)
                if positions:
                    st.success(f"Pattern '{pat}' found at position(s) {positions}")
                else:
                    st.warning(f"Pattern '{pat}' not found — rejected")

                if trace:
                    step_key = "dfa_step"
                    max_step = len(trace)
                    if step_key not in st.session_state or st.session_state[step_key] > max_step:
                        st.session_state[step_key] = max_step
                    c_sl, c_btn = st.columns([4, 1])
                    with c_btn:
                        st.write("")
                        if st.button("Next step", key="dfa_next"):
                            st.session_state[step_key] = (
                                1 if st.session_state[step_key] >= max_step else st.session_state[step_key] + 1
                            )
                    with c_sl:
                        step_num = st.slider("Inspect step", 0, max_step, key=step_key)

                    visited = {model.start}
                    used_edges = set()
                    current = model.start
                    for row in trace[:step_num]:
                        visited.add(row["from"])
                        visited.add(row["to"])
                        used_edges.add((row["from"], row["to"]))
                        current = row["to"]
                else:
                    visited, used_edges, current = {model.start}, set(), model.start

                dot, capped = dfa_dot(
                    model,
                    visited_states=visited,
                    current_state=current,
                    used_edges=used_edges,
                )
                st.graphviz_chart(dot)
                if capped:
                    st.caption("Diagram capped to the first 18 states to keep labels readable.")
                _how_to_read(
                    "Circles are states (double circle = accepting), with an arrow pointing into start state q0.",
                    "Visited states and used edges turn teal; the current state is highlighted in amber.",
                )

                trace_rows = [
                    {
                        "Step": r["step"],
                        "Symbol read": r["symbol"],
                        "From state": f"q{r['from']}",
                        "To state": f"q{r['to']}",
                        "Match": "Yes" if r["match"] else "",
                    }
                    for r in trace
                ]
                st.dataframe(trace_rows, use_container_width=True)

            elif section == "NFA":
                pats = tuple(clean_patterns(pattern_input))
                model, matches, trace = _run_nfa(sequence, pats)
                found_any = any(matches.values())
                if found_any:
                    summary = ", ".join(f"{p}: {pos}" for p, pos in matches.items() if pos)
                    st.success(f"Matches found — {summary}")
                else:
                    st.warning("No pattern matches found in the sequence.")

                eps_map = {0: {1}} if show_eps_example and len(model.states) > 1 else None

                if trace:
                    step_num = st.slider("Inspect step", 0, len(trace), len(trace), key="nfa_step")
                    active_states = {model.start} if step_num == 0 else set(trace[step_num - 1]["after"])
                else:
                    active_states = {model.start}

                if eps_map:
                    closure = NFA.epsilon_closure(active_states, eps_map)
                    st.caption(
                        f"Epsilon closure of active states {model.label_set(active_states)} "
                        f"= {model.label_set(closure)}"
                    )

                dot, capped = nfa_dot(model, active_states=active_states, epsilon_transitions=eps_map)
                st.graphviz_chart(dot)
                if capped:
                    st.caption("Diagram capped to the first 24 states to keep labels readable.")
                _how_to_read(
                    "Each chain branches from q0 for one pattern; dashed edges (ε) jump without reading a base.",
                    "All currently active states at the selected step are highlighted in amber.",
                )

                trace_rows = [
                    {
                        "Step": r["step"],
                        "Symbol": r["symbol"],
                        "Active states": model.label_set(r["after"]),
                        "Matches": ", ".join(f"{p}@{s}" for p, s in r["found"]) or "-",
                    }
                    for r in trace
                ]
                st.dataframe(trace_rows, use_container_width=True)

            elif section == "Regex":
                st.markdown(f"**Pattern:** `{pattern_input.strip()}`")
                thompson, matches, dot, capped = _run_regex(sequence, pattern_input)
                if matches:
                    st.success(f"{len(matches)} match(es) found")
                else:
                    st.warning("No matches found for this regular expression.")

                st.markdown("**Highlighted matches in sequence**")
                st.markdown(_highlight_regex_html(sequence, matches), unsafe_allow_html=True)

                if matches:
                    table_rows = [
                        {"Match": m["match"], "Start (1-based)": m["start"], "End (1-based)": m["end"]}
                        for m in matches
                    ]
                    st.dataframe(table_rows, use_container_width=True)

                st.markdown("**Thompson NFA construction**")
                st.graphviz_chart(dot)
                if capped:
                    st.caption("Diagram capped to the first 30 states to keep labels readable.")
                _how_to_read(
                    "Thompson construction converts your regex into an NFA with dashed ε-transitions for choices and repeats.",
                    "Matching substrings in your DNA sequence above are highlighted with an amber background.",
                )

            elif section == "Turing Machine":
                pat = clean_pattern(pattern_input)
                machine, accepted, trace = _run_tm(sequence, pat)
                if accepted:
                    st.success(f"Accepted by the Turing machine (pattern '{pat}' found)")
                else:
                    st.warning(f"Rejected by the Turing machine (pattern '{pat}' not found)")

                if trace:
                    tm_key = "tm_step"
                    max_idx = len(trace) - 1
                    if tm_key not in st.session_state or st.session_state[tm_key] > max_idx:
                        st.session_state[tm_key] = max_idx

                    b_prev, b_sl, b_next = st.columns([1, 4, 1])
                    with b_prev:
                        st.write("")
                        if st.button("Previous", key="tm_prev"):
                            st.session_state[tm_key] = max(0, st.session_state[tm_key] - 1)
                    with b_next:
                        st.write("")
                        if st.button("Next", key="tm_next"):
                            st.session_state[tm_key] = min(max_idx, st.session_state[tm_key] + 1)
                    with b_sl:
                        step_idx = st.slider("Replay step", 0, max_idx, key=tm_key)

                    row = trace[step_idx]
                    st.markdown(
                        f"**Step {step_idx + 1} of {len(trace)}** · State `{row['state']}` -> `{row['next_state']}` · "
                        f"Read `{row['read']}`, Write `{row['write']}`, Move `{row['move']}`"
                    )
                    st.markdown(turing_tape_html(row["tape"], row["head"], window=15), unsafe_allow_html=True)

                    dot, capped = turing_dot(
                        machine,
                        current_state=row["next_state"],
                        last_edge=(row["state"], row["next_state"]),
                    )
                else:
                    dot, capped = turing_dot(machine, current_state=machine.start_state)

                st.graphviz_chart(dot)
                if capped:
                    st.caption("Diagram capped to the first 12 core states plus ACCEPT/REJECT.")
                _how_to_read(
                    "Edges are labeled 'read -> write, move' (R moves right, S stays).",
                    "The teal arrow above the tape marks the current head cell; the active state is amber.",
                )

                trace_rows = [
                    {
                        "Step": idx + 1,
                        "State": r["state"],
                        "Read": r["read"],
                        "Write": r["write"],
                        "Move": r["move"],
                        "Next": r["next_state"],
                        "Tape window": format_tape_window(r["tape"], r["head"]),
                    }
                    for idx, r in enumerate(trace)
                ]
                st.dataframe(trace_rows, use_container_width=True)

            elif section == "CFG Workspace":
                grammar, accepted, steps, tree_dot, capped, reason = _run_cfg(sequence, grammar_choice)
                if accepted:
                    st.success("Whole string accepted by the grammar")
                else:
                    st.warning("Whole string rejected by the grammar")
                    if reason:
                        st.error(f"Why parsing failed: {reason}")

                st.markdown("**Production rules**")
                st.code(grammar.rules_text())

                if accepted and steps:
                    st.markdown("**Leftmost derivation**")
                    st.code(" => ".join(steps))
                    if tree_dot:
                        st.markdown("**Parse tree**")
                        st.graphviz_chart(tree_dot, use_container_width=True)
                        if capped:
                            st.caption("Parse tree capped to the first 80 nodes for readability.")
                        _how_to_read(
                            "Internal teal circles are grammar variables (S) expanding top-down.",
                            "Leaf boxes at the bottom show the A, C, G, T bases in nucleotide colors.",
                        )

            elif section == "PDA Workspace":
                machine, accepted, trace = _run_pda(sequence, pda_choice)
                if accepted:
                    st.success("Accepted by the pushdown automaton")
                else:
                    st.warning("Rejected by the pushdown automaton — no accepting stack path exists.")

                if trace:
                    step_idx = st.slider("Inspect PDA step", 0, len(trace) - 1, len(trace) - 1, key="pda_step")
                    sel = trace[step_idx]
                    prev_state = trace[step_idx - 1]["state"] if step_idx > 0 else None
                    last_edge = (prev_state, sel["state"]) if prev_state else None
                    dot = pda_dot(machine, current_state=sel["state"], last_edge=last_edge)

                    col_g, col_s = st.columns([3, 1])
                    with col_g:
                        st.graphviz_chart(dot)
                    with col_s:
                        st.markdown(f"**Stack at step {step_idx}**")
                        st.markdown(pda_stack_html(sel["stack"]), unsafe_allow_html=True)

                    trace_rows = [
                        {
                            "Step": idx,
                            "State": item["state"],
                            "Read so far": sequence[: item["read"]] or "-",
                            "Stack (top first)": " ".join(item["stack"]) if item["stack"] else "(empty)",
                        }
                        for idx, item in enumerate(trace)
                    ]
                    st.dataframe(trace_rows, use_container_width=True)
                else:
                    dot = pda_dot(machine, current_state=machine.start)
                    st.graphviz_chart(dot)

                _how_to_read(
                    "Transitions are labeled 'input, pop -> push' (ε means read, pop, or push nothing).",
                    "The vertical stack on the right shows the top symbol at the top in amber.",
                )

        except (ValidationError, ValueError, re.error, RegexSyntaxError, PDAExecutionLimitExceeded) as error:
            st.error(f"Could not run recognition: {error}")
