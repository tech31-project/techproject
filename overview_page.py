"""Overview page for DNA Sequence Recognition Studio."""

from html import escape
import streamlit as st

from models.mutations import (
    NUCLEOTIDE_HEX,
    analyze_mutations,
    codon_changes_via_automata,
    colorize_sequence_html,
    render_alignment_html,
)
from models.sequence_analysis import analyze
from validators import ValidationError, clean_dna_input


@st.cache_data(show_spinner=False)
def _cached_analyze(seq: str):
    return analyze(seq)


@st.cache_data(show_spinner=False)
def _cached_mutations(ref: str, sam: str):
    return analyze_mutations(ref, sam)


@st.cache_data(show_spinner=False)
def _cached_codon_changes(ref: str, sam: str):
    return codon_changes_via_automata(ref, sam)


# Sickle cell simplified demo (HBB gene, codon 7: GAG Glu -> GTG Val)
_SICKLE_REF = "ATGGTGCACCTGACTCCTGAGGAGAAGTCTGCC"
_SICKLE_SAM = "ATGGTGCACCTGACTCCTGTGGAGAAGTCTGCC"

# Frameshift demo (-1 deletion, shifts downstream reading frame)
_FRAMESHIFT_REF = "ATGGCCATTGTAATGGGCCGC"
_FRAMESHIFT_SAM = "ATGGCCATTGTATGGGCCGC"


def _highlight_pattern_html(sequence: str, pattern: str) -> str:
    """Highlight all occurrences of `pattern` in `sequence` with amber background."""
    if not pattern:
        return colorize_sequence_html(sequence)
    n = len(sequence)
    m = len(pattern)
    matched_indices = set()
    for i in range(n - m + 1):
        if sequence[i : i + m] == pattern:
            matched_indices.update(range(i, i + m))

    spans = []
    for idx, ch in enumerate(sequence):
        color = NUCLEOTIDE_HEX.get(ch, "#0F1F2E")
        if idx in matched_indices:
            spans.append(
                f'<span style="background:#FDF4E3;border-bottom:2px solid #C98A2B;'
                f'color:{color};font-weight:700;padding:1px 2px;border-radius:3px;">{escape(ch)}</span>'
            )
        else:
            spans.append(f'<span style="color:{color};font-weight:700;">{escape(ch)}</span>')
    return (
        '<div style="font-family:IBM Plex Mono,Consolas,monospace;font-size:15px;'
        'letter-spacing:1px;word-break:break-all;background:#FFFFFF;padding:10px 12px;'
        'border:1px solid #D5DEDC;border-radius:8px;">'
        + "".join(spans)
        + "</div>"
    )


def render_overview() -> None:
    """Render the student-friendly Overview page."""
    st.subheader("What this studio does")
    st.write(
        "DNA Sequence Recognition Studio lets you test how classic models from computer science "
        "read, match, and validate DNA sequences. Everything runs locally on your machine, so you can "
        "experiment freely with patterns, mutations, and grammar rules."
    )

    st.table([
        {"Tool": "DFA", "Best for": "Fast exact pattern search (one deterministic path per letter)"},
        {"Tool": "NFA", "Best for": "Flexible patterns with choices or multiple motifs at once"},
        {"Tool": "Regex", "Best for": "Compact pattern descriptions with wildcards and repeats"},
        {"Tool": "Turing machine", "Best for": "General computation on the sequence using a tape and head"},
        {"Tool": "CFG and PDA", "Best for": "Nested or paired structures like hairpins in RNA"},
    ])

    st.divider()

    # 2. Mutation explorer (high on the page)
    st.subheader("Mutation explorer")
    st.write(
        "Compare a reference DNA sequence against a sample sequence to see every substitution, "
        "insertion, and deletion, plus how coding changes affect amino acids."
    )

    if "mut_ref" not in st.session_state:
        st.session_state["mut_ref"] = _SICKLE_REF
    if "mut_sam" not in st.session_state:
        st.session_state["mut_sam"] = _SICKLE_SAM

    st.caption(
        "Built-in demos use simplified sequences. The sickle cell example mirrors the real "
        "HBB codon-7 substitution (GAG Glu → GTG Val); the frameshift is a 1-base deletion."
    )
    ex_col1, ex_col2, ex_col3 = st.columns([1.6, 1.6, 2])
    with ex_col1:
        if st.button("Demo: Sickle cell (HBB Glu→Val)", key="mut_load_sickle"):
            st.session_state["mut_ref"] = _SICKLE_REF
            st.session_state["mut_sam"] = _SICKLE_SAM
            st.session_state["mut_ran"] = True
            st.rerun()
    with ex_col2:
        if st.button("Demo: Frameshift deletion (−1 bp)", key="mut_load_indel"):
            st.session_state["mut_ref"] = _FRAMESHIFT_REF
            st.session_state["mut_sam"] = _FRAMESHIFT_SAM
            st.session_state["mut_ran"] = True
            st.rerun()

    col_ref, col_sam = st.columns(2)
    with col_ref:
        ref_raw = st.text_area("Reference sequence", key="mut_ref", height=84)
    with col_sam:
        sam_raw = st.text_area("Sample sequence", key="mut_sam", height=84)

    allow_u_mut = st.checkbox("Allow RNA 'U' (convert U -> T)", value=False, key="mut_allow_u")

    if st.button("Compare for mutations", type="primary", key="mut_run"):
        st.session_state["mut_ran"] = True

    if st.session_state.get("mut_ran", True):
        try:
            ref_clean, ref_notices = clean_dna_input(ref_raw, allow_u=allow_u_mut)
            sam_clean, sam_notices = clean_dna_input(sam_raw, allow_u=allow_u_mut)
            for note in ref_notices:
                st.caption(f"Reference: {note}")
            for note in sam_notices:
                st.caption(f"Sample: {note}")

            result = _cached_mutations(ref_clean, sam_clean)
            st.markdown("**Aligned view** (differences highlighted)")
            st.markdown(
                render_alignment_html(result["ref_aligned"], result["sam_aligned"]),
                unsafe_allow_html=True,
            )

            m1, m2, m3, m4 = st.columns(4)
            m1.metric("Total mutations", result["total"])
            m2.metric("Substitutions", result["counts"]["Substitution"])
            m3.metric("Insertions", result["counts"]["Insertion"])
            m4.metric("Deletions", result["counts"]["Deletion"])

            if result["in_frame"]:
                if result["frameshift"]:
                    st.warning(
                        "Frameshift detected: an insertion or deletion is not a multiple of 3, "
                        "which shifts every downstream codon."
                    )
                st.caption(
                    f"Reference protein: {' - '.join(result['ref_protein']) or '(too short)'}"
                )
                st.caption(
                    f"Sample protein:    {' - '.join(result['sam_protein']) or '(too short)'}"
                )

            if result["edits"]:
                st.dataframe(result["edits"], use_container_width=True)
            else:
                st.info("No differences found — the reference and sample sequences are identical.")

            st.markdown("**Start and stop codons found by the automata (NFA)**")
            codon_data = _cached_codon_changes(ref_clean, sam_clean)
            codon_rows = []
            role = {"ATG": "Start", "TAA": "Stop (Ochre)", "TAG": "Stop (Amber)", "TGA": "Stop (Opal)"}
            for pat, info in codon_data.items():
                codon_rows.append({
                    "Codon": pat,
                    "Role": role[pat],
                    "In reference": ", ".join(map(str, info["in_reference"])) or "—",
                    "In sample": ", ".join(map(str, info["in_sample"])) or "—",
                    "Lost": ", ".join(map(str, info["lost"])) or "—",
                    "Gained": ", ".join(map(str, info["gained"])) or "—",
                })
            st.dataframe(codon_rows, use_container_width=True)
            st.caption(
                "Positions are 1-based. Lost = in the reference but not at the matching place in the sample "
                "(reference position). Gained = the reverse (sample position). A codon that only moved is neither."
            )

            with st.expander("What these mutation types mean"):
                st.write(
                    "- **Substitution (point mutation)**: one base is swapped for another. "
                    "In a coding frame starting at ATG, it can be **silent** (same amino acid), "
                    "**missense** (different amino acid), or **nonsense** (early STOP codon).\n"
                    "- **Insertion**: one or more extra bases are added to the sample.\n"
                    "- **Deletion**: one or more bases from the reference are missing in the sample.\n"
                    "- **Frameshift**: an insertion or deletion whose length is not a multiple of 3 "
                    "shifts how triplets are grouped into codons."
                )

        except ValidationError as exc:
            st.error(f"Could not compare sequences: {exc}")

    st.info(
        "**Why mutations matter:** Mutations can be harmless, harmful, or beneficial. "
        "Because DNA is read in three-letter codons, a single changed letter can swap one amino acid "
        "for another, create an early stop signal, or do nothing at all if the new codon still codes "
        "for the same amino acid. Insertions or deletions not divisible by three shift the entire reading frame."
    )

    st.divider()

    # 3. Quick sequence check
    st.subheader("Quick sequence check")
    if "quick_seq" not in st.session_state:
        st.session_state["quick_seq"] = "ATGCGTTAATAGGAATTCATGCG"
    if "quick_pattern" not in st.session_state:
        st.session_state["quick_pattern"] = ""

    quick_raw = st.text_area("Sequence to inspect", key="quick_seq", height=84)
    allow_u_quick = st.checkbox("Allow RNA 'U' (convert U -> T)", value=False, key="quick_allow_u")

    if st.button("Run quick check", key="quick_run"):
        st.session_state["quick_pattern"] = ""

    try:
        q_clean, q_notices = clean_dna_input(quick_raw, allow_u=allow_u_quick)
        for note in q_notices:
            st.caption(note)
        info = _cached_analyze(q_clean)
        counts = info["counts"]

        c1, c2 = st.columns(2)
        c1.metric("Length", f"{info['length']} bp")
        c2.metric("GC content", f"{info['GC %']:.1f}%")
        st.progress(min(max(info["GC %"] / 100.0, 0.0), 1.0))

        b1, b2, b3, b4 = st.columns(4)
        for col, base in zip((b1, b2, b3, b4), ("A", "C", "G", "T")):
            color = NUCLEOTIDE_HEX[base]
            col.markdown(
                f'<div style="background:#FFFFFF;border:1px solid #D5DEDC;border-radius:8px;padding:10px 12px;">'
                f'<div style="font-size:13px;color:#3E5560;">Base <strong style="color:{color};font-size:15px;">{base}</strong></div>'
                f'<div style="font-size:22px;font-weight:700;color:#0F1F2E;">{counts[base]}</div>'
                f'</div>',
                unsafe_allow_html=True,
            )

        active_pat = st.session_state.get("quick_pattern", "")
        if active_pat:
            positions = [
                i + 1
                for i in range(len(q_clean) - len(active_pat) + 1)
                if q_clean[i : i + len(active_pat)] == active_pat
            ]
            st.write(
                f"Searching for **{active_pat}**: found **{len(positions)}** time(s)"
                + (f" at position(s) {positions}" if positions else ".")
            )
            st.markdown(_highlight_pattern_html(q_clean, active_pat), unsafe_allow_html=True)
        else:
            st.markdown("**Validated sequence**")
            st.markdown(colorize_sequence_html(q_clean), unsafe_allow_html=True)

        st.markdown("**Reverse complement**")
        st.markdown(colorize_sequence_html(info["reverse_complement"]), unsafe_allow_html=True)
    except ValidationError as exc:
        st.error(f"Quick check error: {exc}")

    st.divider()

    # 4. Patterns worth knowing
    st.subheader("Patterns worth knowing")
    motifs = [
        ("ATG", "The start codon where protein translation begins."),
        ("TAA", "A stop codon that signals the end of translation."),
        ("TAG", "A stop codon (amber) that ends protein synthesis."),
        ("TGA", "A stop codon (opal) that ends protein synthesis."),
        ("TATAAA", "The TATA box, a common promoter signal before genes."),
        ("GAATTC", "The EcoRI restriction site where the EcoRI enzyme cuts DNA."),
        ("CGCG", "CG repeats, linked to CpG islands near gene promoters."),
    ]
    for idx, (motif, desc) in enumerate(motifs):
        col_m, col_d, col_b = st.columns([1.2, 4.5, 1.3])
        col_m.code(motif)
        col_d.write(desc)
        if col_b.button("Search this", key=f"search_motif_{idx}"):
            st.session_state["quick_pattern"] = motif
            st.rerun()

    st.divider()

    # 5. How to use the labs
    st.subheader("How to use the labs")
    st.markdown(
        "1. **Analyze a sequence** in Quick sequence check or the DNA Analysis lab to clean headers and check GC content.\n"
        "2. **Search a pattern with DFA** to watch a single deterministic state machine scan left to right.\n"
        "3. **Try NFA and Regex** when you want multiple motifs at once or compact pattern syntax.\n"
        "4. **Explore mutations** above (or in Compare Sequences) to see how single-letter edits and indels change a sequence."
    )
