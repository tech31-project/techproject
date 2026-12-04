"""Streamlit dashboard for the DNA Sequence Recognition Studio."""

import re

import streamlit as st

from models import (BASIC_DNA_GRAMMAR, COMPLEMENTARY_GRAMMAR, DFA, NFA,
                    PDAExecutionLimitExceeded, TuringMachine,
                    build_complementary_pda, find_matches, pda_from_cfg)
from validators import ValidationError, clean_sequence, clean_patterns
from models.diagram import automaton_svg
from models.sequence_analysis import analyze, compare

st.set_page_config(page_title="DNA Sequence Recognition Studio",
                   page_icon="D", layout="wide", initial_sidebar_state="expanded")
st.markdown("""
<style>
.stApp{background:#f8fafc;color:#172033;font-family:Inter,ui-sans-serif,system-ui,sans-serif}
.block-container{max-width:1240px;padding:2rem 2.4rem 4rem}
section[data-testid="stSidebar"]{background:#fff;border-right:1px solid #e8edf4}
div[data-testid="stVerticalBlockBorderWrapper"]{background:#fff;border:1px solid #e8edf4;border-radius:16px;box-shadow:0 6px 20px rgba(23,32,51,.045)}
.hero{display:grid;grid-template-columns:1fr 250px;align-items:center;gap:1rem;padding:1.65rem 1.9rem;
border:1px solid #303943;border-radius:18px;background:linear-gradient(110deg,#151b22,#111820 70%,#15202a);margin-bottom:1.35rem;}
.hero h1{font-size:2rem;letter-spacing:-.035em;margin:0;color:#172033;font-weight:650}
.hero p{color:#64748b;margin:.55rem 0 0;font-size:.98rem}
.helix{height:122px;position:relative;overflow:hidden;border-left:1px solid #35404a}
.helix:before,.helix:after{content:"";position:absolute;top:-18px;left:40%;width:70px;height:155px;border:2px solid transparent;border-radius:50%;transform:rotate(28deg);}
.helix:before{border-left-color:#57c7c2;border-right-color:#57c7c2;animation:drift 7s ease-in-out infinite alternate}
.helix:after{border-left-color:#9a8be8;border-right-color:#9a8be8;transform:rotate(-28deg);animation:drift 7s ease-in-out infinite alternate-reverse}
@keyframes drift{to{transform:rotate(28deg) translateY(5px)}}
[data-testid="stMetric"]{background:#fff;border:1px solid #e8edf4;padding:1rem;border-radius:14px}
button[kind="primary"]{background:#6366f1;border-color:#6366f1;color:#fff;font-weight:650}
button[kind="primary"]:hover{background:#5558db;border-color:#5558db}
input,textarea{background:#fff!important}
@media(max-width:700px){.block-container{padding:1rem}.hero{grid-template-columns:1fr}.helix{display:none}.hero h1{font-size:1.55rem}}
</style>
<div class="hero"><div><h1>DNA Sequence Recognition Studio</h1>
<p>Explore DNA patterns through computational theory · Local research studio</p></div><div class="helix" aria-hidden="true"></div></div>
""", unsafe_allow_html=True)

st.sidebar.title("Studio Navigation")
section = st.sidebar.radio("Choose a lab", ["Overview", "DNA Analysis", "Compare Sequences", "DFA", "NFA", "Regex",
    "Turing Machine", "CFG Workspace", "PDA Workspace", "About DNA", "Research & Limits"])
st.sidebar.caption("Core concepts first · CFG and PDA preserved as additional labs")

if section == "Overview":
    st.subheader("A hands-on lab for pattern recognition")
    st.write("Compare four core computational models, then explore CFG and PDA as additional concepts. All processing runs locally.")
    cols = st.columns(4)
    for col, title, body in zip(cols, ["DFA", "NFA", "Regex", "Turing Machine"],
        ["One deterministic path", "Sets of active states", "Flexible pattern syntax", "Tape, head, and transitions"]):
        with col:
            st.metric(title, "CORE")
            st.caption(body)
    st.markdown("#### Additional concepts")
    a,b=st.columns(2)
    a.info("CFG · Whole-string membership and derivations")
    b.info("PDA · Stack-machine verification for context-free languages")
    st.markdown("#### Quick start")
    st.code("Sequence: ATGCGTTAA TAG\nPatterns: ATG, TAA, TAG")
elif section == "About DNA":
    st.subheader("The DNA alphabet")
    st.write("A — Adenine · T — Thymine · G — Guanine · C — Cytosine. Inputs are normalized to uppercase and validated before recognition.")
else:
    st.subheader(section)
    st.write({"DFA":"A deterministic finite automaton follows exactly one transition per input symbol.",
      "NFA":"A nondeterministic finite automaton tracks a set of possible states. The combined pattern matcher uses no epsilon edges; the model also provides epsilon-closure support.",
      "Regex":"Python regular-expression search finds DNA substrings and reports one-based positions.",
      "Turing Machine":"A deterministic single-tape machine reads and writes tape cells and moves its head using explicit transitions.",
      "Turing Machine":"A deterministic single-tape machine applies transitions to the tape until it halts.",
      "CFG Workspace":"CFG checks whether the complete sequence can be derived from the selected grammar.",
      "PDA Workspace":"PDA explores stack configurations using push, pop, and epsilon transitions.",
      "DNA Analysis":"Composition statistics and reverse complements are calculated from the validated sequence.",
      "Compare Sequences":"Global edit alignment reports substitutions, insertions, and deletions.",
      "Research & Limits":"Formal pattern recognition can support educational exploration of sequence differences; this is not clinical testing."}[section])
    if section == "Research & Limits":
        st.write("Mutation comparison here is a simple educational global alignment. It does not classify variants or diagnose disease. Research applications include genomics, pathogen surveillance, evolution, and biotechnology.")
        st.stop()
    raw = st.text_area("DNA sequence", value="ATGCGTTAA TAG", height=90)
    uploaded = st.file_uploader("Or upload TXT / FASTA", type=["txt","fa","fasta"])
    if uploaded:
        raw = uploaded.getvalue().decode("utf-8", errors="replace")
        raw = "".join(line.strip() for line in raw.splitlines() if not line.startswith(">"))
    pattern = st.text_input("Pattern", "ATG")
    if section == "NFA":
        pattern = st.text_input("Patterns (comma or space separated)", "ATG, TAA, TAG")
    if section == "Regex":
        pattern = st.text_input("Regular expression", "ATG|TAA|TAG")
    if section == "CFG Workspace":
        grammar = st.selectbox("Grammar", ["Complementary pairs", "All DNA strings"])
    if section == "PDA Workspace":
        grammar = st.selectbox("PDA construction", ["Hand-designed complementary PDA", "General CFG-to-PDA"])
    if section == "Compare Sequences":
        reference = st.text_input("Reference sequence", "ATGCGTAC")
    if section in ("DNA Analysis", "Compare Sequences"):
        pass
    if st.button("▶ Run recognition", type="primary", use_container_width=True):
        try:
            sequence = clean_sequence(raw)
            if section == "DNA Analysis":
                data=analyze(sequence); st.metric("Length",data["length"]); st.metric("GC content",f'{data["GC %"]:.1f}%')
                st.bar_chart(data["counts"]); st.json({k:v for k,v in data.items() if k!="sequence"})
            elif section == "Compare Sequences":
                edits=compare(reference,sequence); st.dataframe(edits,use_container_width=True); st.download_button("Download comparison CSV", "type,reference_position,sample_position,reference,sample\n"+"\n".join(f'{x["type"]},{x["reference_position"]},{x["sample_position"]},{x["reference"]},{x["sample"]}' for x in edits),"comparison.csv")
            elif section == "DFA":
                clean=clean_patterns(pattern)[0]; model=DFA(clean); positions, trace=model.run(sequence)
                st.success(f"Pattern found at positions {positions}" if positions else "Pattern not found — rejected")
                st.dataframe(trace, use_container_width=True)
                edges=[(f'q{s}',f'q{t}',label) for (s,label),t in model.delta.items()]
                svg=automaton_svg([f'q{s}' for s in model.states],edges,'q0',{f'q{s}' for s in model.accepting})
                st.image(svg); st.download_button("Download DFA SVG",svg,"dfa.svg","image/svg+xml")
            elif section == "NFA":
                patterns = clean_patterns(pattern)
                model=NFA(patterns); matches, trace=model.run(sequence)
                st.success(str(matches)); st.dataframe(trace, use_container_width=True)
                edges=[(model.labels[s],model.labels[t],sym) for (s,sym),targets in model.delta.items() for t in targets]
                svg=automaton_svg([model.labels[s] for s in model.states],edges,model.labels[0],{model.labels[s] for s in model.accepting})
                st.image(svg); st.download_button("Download NFA SVG",svg,"nfa.svg","image/svg+xml")
            elif section == "Regex":
                matches=find_matches(sequence, pattern)
                st.success(f"{len(matches)} match(es)")
                st.dataframe(matches, use_container_width=True)
            elif section == "Turing Machine":
                accepted, trace=TuringMachine(pattern.upper()).run(sequence)
                st.success("Accepted by the Turing machine" if accepted else "Rejected by the Turing machine")
                st.dataframe(trace, use_container_width=True)
            elif section == "CFG Workspace":
                grammar = COMPLEMENTARY_GRAMMAR if grammar == "Complementary pairs" else BASIC_DNA_GRAMMAR
                accepted=grammar.accepts(sequence); st.success("Whole string accepted" if accepted else "Whole string rejected")
                st.code(grammar.formal_definition())
                if accepted:
                    steps=grammar.derivation_steps(sequence); st.write("Leftmost derivation"); st.code(" ⇒ ".join(steps))
                    tree="<svg xmlns='http://www.w3.org/2000/svg' width='900' height='100'><rect width='100%' height='100%' fill='white'/><text x='15' y='45' font-size='16'>"+" → ".join(steps)+"</text></svg>"
                    st.image(tree); st.download_button("Download derivation SVG",tree,"cfg-derivation.svg","image/svg+xml")
            elif section == "PDA Workspace":
                machine=build_complementary_pda() if grammar=="Hand-designed complementary PDA" else pda_from_cfg(COMPLEMENTARY_GRAMMAR)
                accepted,trace=machine.run(sequence); st.success("PDA accepted" if accepted else "PDA rejected")
                st.code(machine.formal_definition()); st.dataframe(trace,use_container_width=True)
                edges=[]
                for state,read,pop,new_state,push in machine.transitions:
                    edges.append((state,new_state,f'{read or "ε"}, {pop or "ε"} → {"".join(push) or "ε"}'))
                svg=automaton_svg(machine.states,edges,machine.start,machine.accepting)
                st.image(svg); st.download_button("Download PDA SVG",svg,"pda.svg","image/svg+xml")
        except (ValidationError, ValueError, re.error, PDAExecutionLimitExceeded) as error:
            st.error(f"Could not run recognition: {error}")
