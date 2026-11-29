# DNA Sequence Pattern Recognition System

Theory of Computation project (Week 5 - CLO 2, 3, 4, 5, 6)
Westcliff University - Professor Kunwar

A Python application that uses three computational models to process DNA sequences over the alphabet **Σ = {A, T, G, C}**:

| Model | What it does here |
|---|---|
| **DFA** (Deterministic Finite Automaton) | Recognizes one specific pattern such as `ATG` |
| **NFA** (Non-Deterministic Finite Automaton) | Provides paths for recognizing several patterns at the same time |
| **CFG** (Context-Free Grammar) | Describes strings built from the DNA alphabet (whole-string membership) |

A **PDA** (Pushdown Automaton) is included as the machine model for context-free languages. It is used to check the CFG results, not as a separate search tool. No Turing machine is implemented, and Python's `re` module is not used for recognition.

## Project objectives
1. Implement a genuine DFA, NFA and CFG in Python.
2. Find every occurrence (including overlapping ones) of DNA patterns, with positions.
3. Show how a CFG describes structure that fixed-pattern automata do not.
4. Combine the models in one menu-driven program with input validation and tests.

## Features
- DFA built from the pattern's prefix (failure) function; prints the formal 5-tuple, the transition table and a step-by-step trace.
- One combined NFA for many patterns; simulation keeps a **set of active states**.
- Overlapping matches; positions are **1-based** (first letter = position 1).
- Two grammars: the basic DNA grammar and the complementary-pair grammar, with printed derivations.
- PDA for the complementary grammar, plus the general CFG-to-PDA construction.
- PDA searches stop after 20,000 explored configurations by default; reaching the limit is reported as **INCONCLUSIVE**, not rejected.
- Dedicated validation module (uppercase conversion, space removal, clear error messages).
- 25 unit tests; diagrams in draw.io and Mermaid format.

## Computational models
**DFA** - for a pattern of length *m*: Q = {q0..qm}, q0 start, F = {qm}. State qi means "the longest prefix of the pattern that ends the text read so far has length i". For `ATG` the table is:

| State | A | T | G | C |
|---|---|---|---|---|
| →q0 | q1 | q0 | q0 | q0 |
| q1 | q1 | q2 | q0 | q0 |
| q2 | q1 | q0 | q3 | q0 |
| q3* | q1 | q0 | q0 | q0 |

**NFA** - start state q0 loops on every symbol (a new match can start anywhere); each pattern has its own chain of states ending in an accepting state. No ε-transitions are needed.

**CFG** - Grammar A: `S → AS | TS | GS | CS | ε` (every DNA string). Grammar B: `S → A S T | T S A | G S C | C S G | ε`. It generates `w` followed by the complement of `w` reversed, for example `AT, TA, GC, CG, AATT, ATAT, GCGC`. Strings such as `ATTA` and `GCTA` are **not** generated. Grammar B is a simplified teaching model of nested pairing; it is **not** a model of real DNA folding.

**PDA** - pushes the first half, guesses the middle, then pops while checking complements. See `models/pda.py`.

## System architecture
```
User Input -> Input Validation -> Model Selection -> DFA / NFA / CFG+PDA
           -> Recognition Processing -> Results Display
```
Diagrams: `diagrams/` (open `.drawio` files at https://app.diagrams.net, or use the `.mmd` Mermaid files).
The models never print or read input; `main.py` does all input and output.

## Installation
1. Install Python 3.8 or newer from https://www.python.org/downloads/ (tick **Add Python to PATH** on Windows).
2. Download or clone this repository. No `pip install` is needed.

## Execution (Windows)
```
cd DNA-Sequence-Recognition
python main.py
```
If `python` is not found, try `py main.py`.

## Sample input and output
Menu option 4 with sequence `ATGCGTTAA TAG` (space removed automatically) and patterns `atg, taa, tag`:

```
DFA vs NFA comparison (same fixed-pattern task):
  Pattern   DFA positions       NFA positions       Same?
  ATG       [1]                 [1]                 YES
  TAA       [7]                 [7]                 YES
  TAG       [10]                [10]                YES
  -> DFA and NFA agree on every pattern.
```
Menu option 1 with `ATGCGTATG` and `ATG` finds `ATG` at positions 1 and 7.
Menu option 3 with `AATT` is accepted by Grammar B with the derivation `S => A S T => A A S T T => A A T T`.

## Testing
```
python -m unittest discover -v
```
Latest run: 28 tests, all passed on Python 3.14.4 (see `TESTING.md` and `TEST_RESULTS.txt`).

## Project structure
```
DNA-Sequence-Recognition/
├── main.py              menu and display
├── validators.py        input validation
├── models/
│   ├── __init__.py
│   ├── dfa.py           DFA
│   ├── nfa.py           NFA
│   ├── cfg.py           CFG recognizer and derivations
│   └── pda.py           PDA and CFG-to-PDA construction
├── tests/
│   ├── __init__.py
│   └── test_patterns.py
├── diagrams/            .drawio, .mmd and generate_diagrams.py
├── TESTING.md
├── TEST_RESULTS.txt
├── README.md
├── requirements.txt
└── .gitignore
```
The suggested structure was kept. Additions: `models/pda.py` (a PDA was requested), `diagrams/generate_diagrams.py` (builds the DFA/NFA/PDA diagrams from the real code), and the testing files.

## Team members
- Ugen Basnet - Team Lead
- Bishesh Chapagain - Team Designer

## Limitations
- The CFG/PDA demonstration is limited to sequences of 200 letters or fewer.
- Grammar B is a simplified model, not real DNA folding.
- The console output is text only (no graphical interface).

## Future improvements
- Graphical interface and animated automaton visualization.
- Load sequences from FASTA files.
- A grammar for stop-codon structure (for example start codon, codons, stop codon).

## GitHub repository
[https://github.com/tech31-project/techproject](https://github.com/tech31-project/techproject)

## Git commands
```
git init
git add .
git commit -m "Week 5: DFA, NFA, CFG and PDA DNA pattern recognition system"
git branch -M main
git remote add origin https://github.com/tech31-project/techproject.git
git push -u origin main
```
