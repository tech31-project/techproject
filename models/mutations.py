"""Sequence alignment, mutation classification, and codon translation helpers."""

from html import escape
from typing import Dict, List, Tuple

from .nfa import NFA as _NFA

NUCLEOTIDE_HEX = {
    "A": "#C8553D",
    "T": "#B9822A",
    "G": "#2F6F8F",
    "C": "#5C8A45",
}

CODON_TABLE: Dict[str, str] = {
    "TTT": "Phe", "TTC": "Phe", "TTA": "Leu", "TTG": "Leu",
    "CTT": "Leu", "CTC": "Leu", "CTA": "Leu", "CTG": "Leu",
    "ATT": "Ile", "ATC": "Ile", "ATA": "Ile", "ATG": "Met",
    "GTT": "Val", "GTC": "Val", "GTA": "Val", "GTG": "Val",
    "TCT": "Ser", "TCC": "Ser", "TCA": "Ser", "TCG": "Ser",
    "CCT": "Pro", "CCC": "Pro", "CCA": "Pro", "CCG": "Pro",
    "ACT": "Thr", "ACC": "Thr", "ACA": "Thr", "ACG": "Thr",
    "GCT": "Ala", "GCC": "Ala", "GCA": "Ala", "GCG": "Ala",
    "TAT": "Tyr", "TAC": "Tyr", "TAA": "STOP", "TAG": "STOP",
    "CAT": "His", "CAC": "His", "CAA": "Gln", "CAG": "Gln",
    "AAT": "Asn", "AAC": "Asn", "AAA": "Lys", "AAG": "Lys",
    "GAT": "Asp", "GAC": "Asp", "GAA": "Glu", "GAG": "Glu",
    "TGT": "Cys", "TGC": "Cys", "TGA": "STOP", "TGG": "Trp",
    "CGT": "Arg", "CGC": "Arg", "CGA": "Arg", "CGG": "Arg",
    "AGT": "Ser", "AGC": "Ser", "AGA": "Arg", "AGG": "Arg",
    "GGT": "Gly", "GGC": "Gly", "GGA": "Gly", "GGG": "Gly",
}


def colorize_sequence_html(sequence: str) -> str:
    """Render a DNA sequence with each base colored by nucleotide."""
    spans = []
    for ch in sequence:
        color = NUCLEOTIDE_HEX.get(ch, "#0F1F2E")
        spans.append(f'<span style="color:{color};font-weight:700;">{escape(ch)}</span>')
    return (
        '<div style="font-family:IBM Plex Mono,Consolas,monospace;font-size:15px;'
        'letter-spacing:1px;word-break:break-all;background:#FFFFFF;padding:10px 12px;'
        'border:1px solid #D5DEDC;border-radius:8px;">'
        + "".join(spans)
        + "</div>"
    )


def translate_dna(sequence: str) -> List[str]:
    """Translate complete triplets from index 0 using the standard codon table."""
    codons = []
    for i in range(0, len(sequence) - 2, 3):
        codon = sequence[i : i + 3]
        codons.append(CODON_TABLE.get(codon, "?"))
    return codons


def align_sequences(reference: str, sample: str) -> Tuple[str, str]:
    """Global edit-distance alignment (Needleman-Wunsch) of two DNA sequences."""
    rows, cols = len(reference) + 1, len(sample) + 1
    dp = [[0] * cols for _ in range(rows)]
    back = [[""] * cols for _ in range(rows)]
    for i in range(1, rows):
        dp[i][0], back[i][0] = i, "D"
    for j in range(1, cols):
        dp[0][j], back[0][j] = j, "I"
    for i in range(1, rows):
        for j in range(1, cols):
            sub_cost = 0 if reference[i - 1] == sample[j - 1] else 1
            options = [
                (dp[i - 1][j - 1] + sub_cost, "M" if sub_cost == 0 else "S"),
                (dp[i - 1][j] + 1, "D"),
                (dp[i][j - 1] + 1, "I"),
            ]
            dp[i][j], back[i][j] = min(options, key=lambda x: x[0])

    ref_out: List[str] = []
    sam_out: List[str] = []
    i, j = len(reference), len(sample)
    while i > 0 or j > 0:
        op = back[i][j]
        if op in ("M", "S"):
            ref_out.append(reference[i - 1])
            sam_out.append(sample[j - 1])
            i -= 1
            j -= 1
        elif op == "D":
            ref_out.append(reference[i - 1])
            sam_out.append("-")
            i -= 1
        else:
            ref_out.append("-")
            sam_out.append(sample[j - 1])
            j -= 1
    return "".join(reversed(ref_out)), "".join(reversed(sam_out))


def _classify_substitution(
    reference: str, sample: str, ref_pos_1based: int, sam_pos_1based: int
) -> Tuple[str, str]:
    """Return (effect_label, codon_detail) for an in-frame substitution.

    Uses independent codon indices for reference and sample so that in-frame
    insertions/deletions before this position are handled correctly.
    """
    r_start = ((ref_pos_1based - 1) // 3) * 3
    s_start = ((sam_pos_1based - 1) // 3) * 3
    if r_start + 3 > len(reference) or s_start + 3 > len(sample):
        return "Partial codon", "-"
    ref_codon = reference[r_start : r_start + 3]
    sam_codon = sample[s_start : s_start + 3]
    ref_aa = CODON_TABLE.get(ref_codon, "?")
    sam_aa = CODON_TABLE.get(sam_codon, "?")
    detail = f"{ref_codon} ({ref_aa}) -> {sam_codon} ({sam_aa})"
    if ref_aa == sam_aa:
        return "Silent", detail
    if sam_aa == "STOP":
        return "Nonsense", detail
    return "Missense", detail


def analyze_mutations(reference: str, sample: str) -> Dict[str, object]:
    """Align reference and sample, classify edits, and annotate codon effects."""
    ref_aligned, sam_aligned = align_sequences(reference, sample)
    in_frame = reference.startswith("ATG") and sample.startswith("ATG")

    edits: List[Dict[str, object]] = []
    ref_pos = 0
    sam_pos = 0
    counts = {"Substitution": 0, "Insertion": 0, "Deletion": 0}
    effect_counts = {"Silent": 0, "Missense": 0, "Nonsense": 0, "Frameshift": 0}

    # Track contiguous indel runs to detect frameshifts (length % 3 != 0)
    idx = 0
    n = len(ref_aligned)
    has_frameshift = False
    while idx < n:
        r_ch = ref_aligned[idx]
        s_ch = sam_aligned[idx]
        if r_ch == s_ch:
            ref_pos += 1
            sam_pos += 1
            idx += 1
            continue
        if r_ch != "-" and s_ch != "-":
            ref_pos += 1
            sam_pos += 1
            counts["Substitution"] += 1
            effect = "-"
            codon_info = "-"
            if in_frame and not has_frameshift:
                effect, codon_info = _classify_substitution(reference, sample, ref_pos, sam_pos)
                if effect in effect_counts:
                    effect_counts[effect] += 1
            elif in_frame and has_frameshift:
                effect = "After frameshift"
            edits.append({
                "Type": "Substitution",
                "Ref pos": ref_pos,
                "Sample pos": sam_pos,
                "Reference": r_ch,
                "Sample": s_ch,
                "Protein effect": effect,
                "Codon change": codon_info,
            })
            idx += 1
        elif r_ch == "-":
            run_start = idx
            inserted = []
            while idx < n and ref_aligned[idx] == "-":
                sam_pos += 1
                inserted.append((sam_pos, sam_aligned[idx]))
                idx += 1
            indel_len = len(inserted)
            is_fs = in_frame and (indel_len % 3 != 0)
            if is_fs:
                has_frameshift = True
                effect_counts["Frameshift"] += 1
            for sp, base in inserted:
                counts["Insertion"] += 1
                edits.append({
                    "Type": "Insertion",
                    "Ref pos": ref_pos,
                    "Sample pos": sp,
                    "Reference": "-",
                    "Sample": base,
                    "Protein effect": "Frameshift" if is_fs else ("In-frame insertion" if in_frame else "-"),
                    "Codon change": "-",
                })
        else:
            deleted = []
            while idx < n and sam_aligned[idx] == "-":
                ref_pos += 1
                deleted.append((ref_pos, ref_aligned[idx]))
                idx += 1
            indel_len = len(deleted)
            is_fs = in_frame and (indel_len % 3 != 0)
            if is_fs:
                has_frameshift = True
                effect_counts["Frameshift"] += 1
            for rp, base in deleted:
                counts["Deletion"] += 1
                edits.append({
                    "Type": "Deletion",
                    "Ref pos": rp,
                    "Sample pos": sam_pos,
                    "Reference": base,
                    "Sample": "-",
                    "Protein effect": "Frameshift" if is_fs else ("In-frame deletion" if in_frame else "-"),
                    "Codon change": "-",
                })

    return {
        "ref_aligned": ref_aligned,
        "sam_aligned": sam_aligned,
        "edits": edits,
        "total": len(edits),
        "counts": counts,
        "effect_counts": effect_counts,
        "in_frame": in_frame,
        "frameshift": has_frameshift,
        "ref_protein": translate_dna(reference) if in_frame else [],
        "sam_protein": translate_dna(sample) if in_frame else [],
    }


def render_alignment_html(ref_aligned: str, sam_aligned: str) -> str:
    """Render a side-by-side aligned view with every difference highlighted."""
    cols = []
    for r_ch, s_ch in zip(ref_aligned, sam_aligned):
        is_diff = r_ch != s_ch
        if r_ch == s_ch:
            marker = "|"
            cell_bg = "#FFFFFF"
            marker_color = "#81918E"
        elif r_ch == "-":
            marker = "+"
            cell_bg = "#E6F2F0"
            marker_color = "#0E6B66"
        elif s_ch == "-":
            marker = "-"
            cell_bg = "#FCECE8"
            marker_color = "#C8553D"
        else:
            marker = "×"
            cell_bg = "#FDF4E3"
            marker_color = "#9E6614"

        r_color = NUCLEOTIDE_HEX.get(r_ch, "#3E5560")
        s_color = NUCLEOTIDE_HEX.get(s_ch, "#3E5560")
        border = "1px solid #C98A2B" if is_diff else "1px solid transparent"
        cols.append(
            f'<div style="display:flex;flex-direction:column;align-items:center;'
            f'padding:3px 4px;border-radius:4px;background:{cell_bg};border:{border};min-width:18px;">'
            f'<span style="color:{r_color};font-weight:700;">{escape(r_ch)}</span>'
            f'<span style="color:{marker_color};font-weight:700;font-size:12px;">{marker}</span>'
            f'<span style="color:{s_color};font-weight:700;">{escape(s_ch)}</span>'
            f'</div>'
        )
    return (
        '<div style="overflow-x:auto;background:#FFFFFF;border:1px solid #D5DEDC;'
        'border-radius:10px;padding:10px 12px;font-family:IBM Plex Mono,Consolas,monospace;font-size:14px;">'
        '<div style="display:flex;gap:10px;align-items:center;">'
        '<div style="display:flex;flex-direction:column;gap:2px;font-size:12px;color:#3E5560;font-weight:600;padding-right:6px;">'
        '<span>Ref</span><span>&nbsp;</span><span>Sam</span></div>'
        f'<div style="display:flex;gap:2px;">{"".join(cols)}</div>'
        '</div></div>'
    )


_CODON_PATTERNS = ("ATG", "TAA", "TAG", "TGA")


def codon_changes_via_automata(reference: str, sample: str) -> Dict[str, Dict[str, list]]:
    """Find start/stop codons in both sequences using the NFA engine and diff them.

    Returns {pattern: {in_reference, in_sample, lost, gained}} with 1-based positions.
    Codons are matched through the alignment, so one that only moved is neither lost nor gained.
    "lost" counts along the reference and "gained" along the sample.
    """
    ref_aligned, sam_aligned = align_sequences(reference, sample)
    ref_columns = [i for i, base in enumerate(ref_aligned) if base != "-"]
    sam_columns = [i for i, base in enumerate(sam_aligned) if base != "-"]
    nfa = _NFA(_CODON_PATTERNS)
    ref_matches = nfa.find_all(reference)
    sam_matches = nfa.find_all(sample)
    result: Dict[str, Dict[str, list]] = {}
    for pattern in _CODON_PATTERNS:
        # Alignment columns of the three letters -> position in the sequence itself.
        ref_at = {tuple(ref_columns[p - 1:p + 2]): p for p in ref_matches[pattern]}
        sam_at = {tuple(sam_columns[p - 1:p + 2]): p for p in sam_matches[pattern]}
        result[pattern] = {
            "in_reference": sorted(ref_at.values()),
            "in_sample": sorted(sam_at.values()),
            "lost": sorted(p for c, p in ref_at.items() if c not in sam_at),
            "gained": sorted(p for c, p in sam_at.items() if c not in ref_at),
        }
    return result
