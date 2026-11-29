"""Generate the project diagrams (draw.io + Mermaid) from the real model code.

Run from the project folder:
    python diagrams/generate_diagrams.py

Output (in the diagrams/ folder):
    dfa_atg.drawio, nfa_multi.drawio, pda_complementary.drawio,
    system_architecture.drawio, cfg_derivation.drawio
    dfa_diagram.mmd, nfa_diagram.mmd, pda_diagram.mmd,
    system_architecture.mmd, cfg_derivation.mmd

The DFA, NFA and PDA diagrams are built from the actual transition tables
in models/, so they always match the code.
Open the .drawio files at https://app.diagrams.net  (File > Open from > Device).
"""

import os
import sys
from xml.sax.saxutils import escape

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

from models import DFA, NFA, build_complementary_pda   # noqa: E402

BASES = "ATGC"

STATE = ("ellipse;whiteSpace=wrap;html=1;aspect=fixed;fillColor=#dae8fc;"
         "strokeColor=#6c8ebf;fontSize=14;")
ACCEPT = ("shape=doubleEllipse;whiteSpace=wrap;html=1;aspect=fixed;"
          "fillColor=#d5e8d4;strokeColor=#82b366;fontSize=14;")
BOX = ("rounded=1;whiteSpace=wrap;html=1;fillColor=#dae8fc;strokeColor=#6c8ebf;"
       "fontSize=14;")
BOX_GREEN = ("rounded=1;whiteSpace=wrap;html=1;fillColor=#d5e8d4;"
             "strokeColor=#82b366;fontSize=14;")
BOX_YELLOW = ("rounded=1;whiteSpace=wrap;html=1;fillColor=#fff2cc;"
              "strokeColor=#d6b656;fontSize=14;")
TEXT = "text;html=1;align=left;verticalAlign=top;whiteSpace=wrap;fontSize=13;"
TITLE = "text;html=1;align=center;verticalAlign=middle;fontSize=18;fontStyle=1;"
EDGE = ("html=1;rounded=0;endArrow=block;fontSize=13;"
        "labelBackgroundColor=#ffffff;")
ORTH = ("edgeStyle=orthogonalEdgeStyle;html=1;rounded=1;endArrow=block;"
        "fontSize=13;labelBackgroundColor=#ffffff;")
LINE = "endArrow=none;html=1;rounded=0;"
NONE_BOX = "text;html=1;align=center;verticalAlign=middle;fontSize=13;"


class Sheet:
    """Tiny helper that writes a draw.io (mxGraph) file."""

    def __init__(self, name, width=1400, height=900):
        self.name, self.width, self.height = name, width, height
        self.cells = []
        self.count = 0

    def _id(self, prefix):
        self.count += 1
        return f"{prefix}{self.count}"

    def vertex(self, value, x, y, w, h, style, cid=None):
        cid = cid or self._id("v")
        self.cells.append(
            f'<mxCell id="{cid}" value="{escape(value, {chr(34): "&quot;"})}" '
            f'style="{style}" vertex="1" parent="1">'
            f'<mxGeometry x="{x}" y="{y}" width="{w}" height="{h}" as="geometry"/>'
            f'</mxCell>')
        return cid

    def edge(self, value, source, target, style, points=None):
        cid = self._id("e")
        pts = ""
        if points:
            pts = '<Array as="points">' + "".join(
                f'<mxPoint x="{px}" y="{py}"/>' for px, py in points) + "</Array>"
        self.cells.append(
            f'<mxCell id="{cid}" value="{escape(value, {chr(34): "&quot;"})}" '
            f'style="{style}" edge="1" parent="1" source="{source}" target="{target}">'
            f'<mxGeometry relative="1" as="geometry">{pts}</mxGeometry></mxCell>')
        return cid

    def save(self, filename):
        xml = (
            '<mxfile host="app.diagrams.net">'
            f'<diagram name="{escape(self.name)}" id="{self.name.replace(" ", "_")}">'
            f'<mxGraphModel dx="1400" dy="800" grid="1" gridSize="10" guides="1" '
            f'tooltips="1" connect="1" arrows="1" fold="1" page="1" pageScale="1" '
            f'pageWidth="{self.width}" pageHeight="{self.height}" math="0" shadow="0">'
            '<root><mxCell id="0"/><mxCell id="1" parent="0"/>'
            + "".join(self.cells) +
            "</root></mxGraphModel></diagram></mxfile>")
        with open(os.path.join(HERE, filename), "w", encoding="utf-8") as f:
            f.write(xml)


def br(lines):
    """Join label lines with an HTML line break (labels use html=1)."""
    return "<br>".join(lines)


# =============================================================== DFA (ATG)
def dfa_diagram(pattern="ATG"):
    dfa = DFA(pattern)
    sheet = Sheet(f"DFA {pattern}", 1300, 700)
    size, gap, left, top = 70, 200, 150, 170
    nodes = {}
    for s in dfa.states:
        style = ACCEPT if s in dfa.accepting else STATE
        nodes[s] = sheet.vertex(f"q{s}", left + s * gap, top, size, size, style)
    sheet.vertex(f"DFA for pattern {pattern}   M = (Q, Σ, δ, q0, F)", 150, 20, 900, 30, TITLE)
    sheet.vertex(
        f"Q = {{{', '.join('q' + str(s) for s in dfa.states)}}}    Σ = {{A, T, G, C}}    "
        f"q0 = start    F = {{q{dfa.m}}}<br>"
        "State qi = the longest prefix of the pattern that ends the text read so far "
        f"has length i.&nbsp; Back arrows are the failure/fallback transitions.",
        150, 60, 1000, 50, TEXT)
    start = sheet.vertex("", 40, top + 25, 20, 20,
                         "ellipse;html=1;fillColor=#000000;strokeColor=#000000;")
    sheet.edge("start", start, nodes[0], EDGE)

    # group transitions that share source and target
    groups = {}
    for symbol in dfa.alphabet:
        for s in dfa.states:
            groups.setdefault((s, dfa.delta[(s, symbol)]), []).append(symbol)

    back = sorted([k for k in groups if k[1] < k[0]],
                  key=lambda k: (k[0] - k[1], k[0]))
    # spread the attachment points along the bottom of every state
    attach = {s: [] for s in dfa.states}
    for k in back:
        attach[k[0]].append((k[1], k, "out"))
        attach[k[1]].append((k[0], k, "in"))
    frac = {}
    for s, items in attach.items():
        items.sort(key=lambda it: it[0])
        for idx, (_, k, role) in enumerate(items):
            frac[(k, role)] = 0.2 + 0.6 * (idx / (len(items) - 1) if len(items) > 1 else 0.5)

    for (s, t), symbols in groups.items():
        label = ", ".join(symbols)
        if t == s + 1:
            sheet.edge(label, nodes[s], nodes[t], EDGE)
        elif t == s:
            x = left + s * gap
            style = (ORTH + "exitX=0.25;exitY=0;entryX=0.75;entryY=0;")
            sheet.edge(label, nodes[s], nodes[s], style,
                       [(x + 0.25 * size, top - 55), (x + 0.75 * size, top - 55)])
        else:
            rank = back.index((s, t))
            depth = top + size + 55 + rank * 38
            fo, fi = frac[((s, t), "out")], frac[((s, t), "in")]
            style = (ORTH + f"exitX={fo:.2f};exitY=1;entryX={fi:.2f};entryY=1;")
            sheet.edge(label, nodes[s], nodes[t], style,
                       [(left + s * gap + fo * size, depth),
                        (left + t * gap + fi * size, depth)])
    sheet.save("dfa_atg.drawio")

    # Mermaid version
    lines = ["flowchart LR", '    start(["start"]) --> q0']
    for s in dfa.states:
        lines.append(f"    q{s}(((q{s})))" if s in dfa.accepting else f"    q{s}((q{s}))")
    for (s, t), symbols in groups.items():
        lines.append(f"    q{s} -->|{', '.join(symbols)}| q{t}")
    with open(os.path.join(HERE, "dfa_diagram.mmd"), "w", encoding="utf-8") as f:
        f.write("%% DFA for pattern ATG (generated from models/dfa.py)\n"
                + "\n".join(lines) + "\n")


# ============================================================ NFA (3 patterns)
def nfa_diagram(patterns=("ATG", "TAA", "TAG")):
    nfa = NFA(list(patterns))
    sheet = Sheet("NFA ATG TAA TAG", 1100, 640)
    size, dx, dy = 70, 150, 130
    base_x, base_y = 330, 130
    mid_y = base_y + dy * (len(patterns) - 1) / 2
    pos = {0: (90, mid_y - size / 2)}
    for s in nfa.states[1:]:
        k, j = (int(v) for v in nfa.labels[s][1:].split("_"))
        pos[s] = (base_x + (j - 1) * dx, base_y - size / 2 + (k - 1) * dy)
    ids = {}
    for s in nfa.states:
        style = ACCEPT if s in nfa.accepting else STATE
        ids[s] = sheet.vertex(nfa.labels[s], pos[s][0], pos[s][1], size, size, style)
    for s, pattern in nfa.accepting.items():
        sheet.vertex(f"accepts {pattern}", pos[s][0] - 10, pos[s][1] + size + 2,
                     size + 20, 24, NONE_BOX)
    sheet.vertex(f"NFA for patterns {', '.join(patterns)}   N = (Q, Σ, δ, q0, F)",
                 90, 15, 900, 30, TITLE)
    sheet.vertex("q0 loops on every symbol, so a new match can start at every position. "
                 "Each pattern has its own chain; the sets of active states are followed together.",
                 90, 50, 950, 40, TEXT)
    start = sheet.vertex("", 20, mid_y - 10, 20, 20,
                         "ellipse;html=1;fillColor=#000000;strokeColor=#000000;")
    sheet.edge("start", start, ids[0], EDGE)

    groups = {}
    for (s, symbol), targets in sorted(
            nfa.delta.items(), key=lambda kv: (kv[0][0], nfa.alphabet.index(kv[0][1]))):
        for t in sorted(targets):
            groups.setdefault((s, t), []).append(symbol)
    for (s, t), symbols in groups.items():
        label = ", ".join(symbols)
        if s == t:
            x, y = pos[s]
            style = ORTH + "exitX=0.25;exitY=0;entryX=0.75;entryY=0;"
            sheet.edge(label, ids[s], ids[s], style,
                       [(x + 0.25 * size, y - 50), (x + 0.75 * size, y - 50)])
        else:
            sheet.edge(label, ids[s], ids[t], EDGE)
    sheet.save("nfa_multi.drawio")

    lines = ["flowchart LR", '    start(["start"]) --> q0', "    q0((q0))"]
    for s in nfa.states[1:]:
        name = nfa.labels[s]
        lines.append(f"    {name}(((\"{name}\"))) " if s in nfa.accepting
                     else f"    {name}((\"{name}\"))")
    for (s, t), symbols in groups.items():
        lines.append(f"    {nfa.labels[s]} -->|{', '.join(symbols)}| {nfa.labels[t]}")
    for s, pattern in nfa.accepting.items():
        lines.append(f"    {nfa.labels[s]} -.- note_{nfa.labels[s]}[accepts {pattern}]")
    with open(os.path.join(HERE, "nfa_diagram.mmd"), "w", encoding="utf-8") as f:
        f.write("%% NFA for ATG, TAA, TAG (generated from models/nfa.py)\n"
                + "\n".join(lines) + "\n")


# =========================================================== PDA (complementary)
def pda_diagram():
    pda = build_complementary_pda()
    sheet = Sheet("PDA complementary", 1300, 520)
    size, left, top, gap = 90, 120, 200, 260
    order = ["q_start", "q_push", "q_pop", "q_accept"]
    ids = {}
    for k, name in enumerate(order):
        style = ACCEPT if name in pda.accepting else STATE
        ids[name] = sheet.vertex(name, left + k * gap, top, size, size, style)
    sheet.vertex("PDA for  S → A S T | T S A | G S C | C S G | ε", 120, 20, 900, 30, TITLE)
    sheet.vertex("Transition label:  read, pop → push.&nbsp; Stack bottom marker = $.&nbsp; "
                 "q_push stores the first half; the ε-move guesses the middle; "
                 "q_pop matches each symbol with its complement.", 120, 60, 1000, 40, TEXT)
    start = sheet.vertex("", 40, top + 35, 20, 20,
                         "ellipse;html=1;fillColor=#000000;strokeColor=#000000;")
    sheet.edge("start", start, ids["q_start"], EDGE)

    groups = {}
    for state, read, pop, new_state, push in pda.transitions:
        text = f"{read or 'ε'}, {pop or 'ε'} → {''.join(push) or 'ε'}"
        groups.setdefault((state, new_state), []).append(text)
    for (s, t), labels in groups.items():
        label = br(labels)
        if s == t:
            x = left + order.index(s) * gap
            style = ORTH + "exitX=0.25;exitY=0;entryX=0.75;entryY=0;"
            sheet.edge(label, ids[s], ids[s], style,
                       [(x + 0.25 * size, top - 85), (x + 0.75 * size, top - 85)])
        else:
            sheet.edge(label, ids[s], ids[t], EDGE)
    sheet.save("pda_complementary.drawio")

    lines = ["flowchart LR", '    start(["start"]) --> q_start',
             "    q_start((q_start))", "    q_push((q_push))", "    q_pop((q_pop))",
             "    q_accept(((q_accept)))"]
    for (s, t), labels in groups.items():
        lines.append(f'    {s} -->|"{"<br/>".join(labels)}"| {t}')
    with open(os.path.join(HERE, "pda_diagram.mmd"), "w", encoding="utf-8") as f:
        f.write("%% PDA for the complementary grammar (generated from models/pda.py)\n"
                + "\n".join(lines) + "\n")


# ============================================================== architecture
def architecture_diagram():
    sheet = Sheet("System architecture", 1000, 900)
    w, h, x = 260, 54, 370
    ys = {}
    layout = [
        ("input", "User Input<br>(DNA sequence, patterns, menu choice)", BOX_YELLOW, 40),
        ("valid", "Input Validation<br>validators.py", BOX, 140),
        ("menu", "Model Selection<br>main.py menu (options 1-5)", BOX, 240),
    ]
    ids = {}
    for key, text, style, y in layout:
        ids[key] = sheet.vertex(text, x, y, w, h, style)
    ids["dfa"] = sheet.vertex("DFA<br>models/dfa.py<br>one pattern", 90, 360, 220, 70, BOX_GREEN)
    ids["nfa"] = sheet.vertex("NFA<br>models/nfa.py<br>several patterns", 390, 360, 220, 70, BOX_GREEN)
    ids["cfg"] = sheet.vertex("CFG + PDA<br>models/cfg.py, models/pda.py<br>whole-string membership",
                              690, 360, 240, 70, BOX_GREEN)
    ids["proc"] = sheet.vertex("Recognition Processing<br>positions (DFA, NFA) / accept or reject (CFG, PDA)",
                               x - 40, 490, w + 80, h, BOX)
    ids["cmp"] = sheet.vertex("DFA vs NFA comparison<br>(option 4)", 720, 490, 200, h, BOX_YELLOW)
    ids["out"] = sheet.vertex("Results Display<br>(console output in main.py)", x, 600, w, h, BOX_YELLOW)
    sheet.edge("", ids["input"], ids["valid"], EDGE)
    sheet.edge("", ids["valid"], ids["menu"], EDGE)
    for key in ("dfa", "nfa", "cfg"):
        sheet.edge("", ids["menu"], ids[key], EDGE)
        sheet.edge("", ids[key], ids["proc"], EDGE)
    sheet.edge("", ids["proc"], ids["out"], EDGE)
    sheet.edge("", ids["proc"], ids["cmp"], EDGE + "dashed=1;")
    sheet.edge("", ids["cmp"], ids["out"], EDGE + "dashed=1;")
    sheet.vertex("Invalid input → error message → back to menu (the program never crashes)",
                 x - 120, 700, w + 240, 30, TEXT)
    sheet.save("system_architecture.drawio")

    with open(os.path.join(HERE, "system_architecture.mmd"), "w", encoding="utf-8") as f:
        f.write("""flowchart TD
    A["User Input<br/>DNA sequence, patterns, menu choice"] --> B["Input Validation<br/>validators.py"]
    B --> C["Model Selection<br/>main.py menu"]
    C --> D["DFA<br/>models/dfa.py"]
    C --> E["NFA<br/>models/nfa.py"]
    C --> F["CFG + PDA<br/>models/cfg.py, models/pda.py"]
    D --> G["Recognition Processing"]
    E --> G
    F --> G
    G --> H["Results Display"]
    G -.->|option 4| I["DFA vs NFA comparison"]
    I -.-> H
    B -.->|invalid input| J["Error message, back to menu"]
""")


# ================================================================ CFG tree
def cfg_tree_diagram():
    sheet = Sheet("CFG derivation AATT", 900, 640)
    r = 56

    def node(label, cx, cy, style=STATE):
        return sheet.vertex(label, cx - r / 2, cy - r / 2, r, r, style)

    sheet.vertex("Derivation tree for AATT in  S → A S T | T S A | G S C | C S G | ε",
                 40, 15, 820, 30, TITLE)
    s1 = node("S", 450, 100)
    a1, s2, t1 = node("A", 300, 210, BOX_GREEN), node("S", 450, 210), node("T", 600, 210, BOX_GREEN)
    a2, s3, t2 = node("A", 350, 320, BOX_GREEN), node("S", 450, 320), node("T", 550, 320, BOX_GREEN)
    eps = node("ε", 450, 430, BOX_GREEN)
    for parent, kids in ((s1, (a1, s2, t1)), (s2, (a2, s3, t2)), (s3, (eps,))):
        for kid in kids:
            sheet.edge("", parent, kid, LINE)
    sheet.vertex("Leaves read left to right: A A ε T T  =  AATT", 250, 480, 400, 30, NONE_BOX)
    sheet.vertex("Leftmost derivation:<br>S ⇒ A S T ⇒ A A S T T ⇒ A A T T<br>"
                 "Rules used: S → A S T (twice), then S → ε",
                 250, 520, 420, 60, NONE_BOX)
    sheet.save("cfg_derivation.drawio")

    with open(os.path.join(HERE, "cfg_derivation.mmd"), "w", encoding="utf-8") as f:
        f.write("""flowchart TD
    S1((S)) --> A1((A))
    S1 --> S2((S))
    S1 --> T1((T))
    S2 --> A2((A))
    S2 --> S3((S))
    S2 --> T2((T))
    S3 --> E((ε))
    %% Leaves left to right: A A ε T T = AATT
    %% Derivation: S => A S T => A A S T T => A A T T
""")


if __name__ == "__main__":
    dfa_diagram("ATG")
    nfa_diagram(("ATG", "TAA", "TAG"))
    pda_diagram()
    architecture_diagram()
    cfg_tree_diagram()
    print("Diagrams written to", HERE)
