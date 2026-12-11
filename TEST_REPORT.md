# Automated Test Report: DNA Sequence Recognition Studio

## 1. Overview

This test suite validates the computational models, input cleaning, DNA composition analysis, sequence comparison, and mutation classification in **DNA Sequence Recognition Studio**. Run the tests with pytest (`python -m pip install -r requirements.txt`).

### How to run the suite

Run all tests from the project root:

```bash
python -m pytest -q
```

Run a single test file (for example, DFA tests):

```bash
python -m pytest tests/test_patterns.py -q
```

Run a single test case:

```bash
python -m pytest -q -k dfa_finds_overlapping
```

---

## 2. Representative Test Cases

| ID | Module | Input | Expected Result | What It Validates |
|---|---|---|---|---|
| TC-01 | `validators` | `"ATGCGTTAA"` | `"ATGCGTTAA"` | Valid uppercase DNA passes unchanged |
| TC-02 | `validators` | `" atg\tcgt\n taa "` | `"ATGCGTTAA"` | Lowercase and whitespace normalization |
| TC-03 | `validators` | `""`, `"   "`, `None` | `ValidationError` | Empty or missing sequence rejection |
| TC-04 | `validators` | `"ATGX"`, `"ATGN"`, `"AT1G"` | `ValidationError` | Invalid character rejection |
| TC-05 | `validators` | `"  atg "` | `"ATG"` | Single pattern trimming and uppercasing |
| TC-06 | `validators` | `"atg, taa\ntag ATG"` | `["ATG", "TAA", "TAG"]` | Multi-pattern splitting and deduplication |
| TC-07 | `validators` | `">seq1\natg cgt\ntaa tag"` | `"ATGCGTTAATAG"` + notices | FASTA header stripping and cleaning notices |
| TC-08 | `validators` | `">header_one\nATGC\n>h2\nTTAA"` | `"ATGCTTAA"` | Multi-line FASTA header removal |
| TC-09 | `validators` | `">only_header\n\n"` | `ValidationError` | Header-only FASTA rejection |
| TC-10 | `validators` | `"augc"`, `allow_u=True` | `"ATGC"` + U notice | Optional RNA uracil to thymine conversion |
| TC-11 | `sequence_analysis` | `"GGCC"`, `"ATAT"`, `"ATGC"` | `100.0%`, `0.0%`, `50.0%` | Exact GC content calculation |
| TC-12 | `sequence_analysis` | `"aaatttgggccc"` | Length 12, 3 each | Base counts sum to sequence length |
| TC-13 | `sequence_analysis` | `"ATGCGTTAA"` | `"TTAACGCAT"` | Reverse complement accuracy |
| TC-14 | `sequence_analysis` | Random 50bp DNA | `revcomp(revcomp(s)) == s` | Involution property of reverse complement |
| TC-15 | `dfa` | Pattern `"ATGCG"` | 6 states, 24 transitions | DFA state count (`m + 1`) and completeness |
| TC-16 | `dfa` | `""` pattern | `ValueError` | Empty pattern rejection |
| TC-17 | `dfa` | `"ATG"` in `"ATGCCC"`, `"CCCATG"` | `[1]`, `[4]` | Match at start and at exact end |
| TC-18 | `dfa` | `"ATA"` in `"ATATATA"` | `[1, 3, 5]` | Overlapping occurrence detection |
| TC-19 | `dfa` | `"AA"` in `"AAAAAAA"` | `[1, 2, 3, 4, 5, 6]` | Homopolymer overlapping matches |
| TC-20 | `dfa` | `"ATG"` in `""` | `[]`, empty trace | Empty sequence handling |
| TC-21 | `dfa` | `"ATGCGT"` in `"ATG"` | `[]` | Pattern longer than sequence |
| TC-22 | `dfa` | `"ATG"` in `"ATGCGTTAA"` | Trace length 9 | Step-by-step trace matches input length |
| TC-23 | `dfa` | 250 seeded random cases | Matches `str.find` reference | Randomized DFA correctness (`seed=315`) |
| TC-24 | `nfa` | `[]` patterns | `ValueError` | Empty pattern list rejection |
| TC-25 | `nfa` | `["ATG", "TAA", "TAG"]` on `"ATGCGTTAATAG"` | `{ATG:[1], TAA:[7], TAG:[10]}` | Multi-pattern parallel recognition |
| TC-26 | `nfa` | `["AAT", "ATA"]` on `"AATA"` | `len(after) > 2` in trace | Genuine nondeterministic active state sets |
| TC-27 | `nfa` | `{0: {1}, 1: {2, 3}, 3: {4}}` | `{0, 1, 2, 3, 4}` | Transitive epsilon closure helper |
| TC-28 | `nfa` | 200 random sequences, 4 patterns | Matches DFA and reference | Randomized multi-pattern NFA agreement |
| TC-29 | `regex_search` | `"ATG\|TAA\|TAG"` on `"ATGCGTTAATAG"` | 3 matches at 1, 7, 10 | Alternation and 1-based positions |
| TC-30 | `regex_search` | `"a[tg]c+"` on `"atccagc"` | `"ATCC"` (1), `"AGC"` (5) | Case-insensitive DNA character classes |
| TC-31 | `regex_search` | `"("`, `"[AT"`, `"*ATG"` | `re.error` | Invalid regex error handling |
| TC-32 | `regex_nfa` | `"A[TG]C+"`, `"(ATG\|TAA){2}"` | Valid `ThompsonNFA` | Thompson epsilon-NFA construction |
| TC-33 | `regex_nfa` | `""`, `"("`, `"A{3,1}"` | `RegexSyntaxError` | Friendly syntax validation errors |
| TC-34 | `turing` | `"ATG"` on `"CATGC"`, `"ATG"` | `True` (`ACCEPT`) | Substring acceptance including exact end |
| TC-35 | `turing` | `"ATG"` on `""`, `"CCCC"` | `False` (`REJECT`) | Rejection on missing pattern |
| TC-36 | `turing` | `"GC"` on `"ATATGAT"` | Halts in `<= len + 1` steps | Head movement and guaranteed halting |
| TC-37 | `cfg` | `"AATT"`, `"GATC"` on Complementary | `True` + derivation | Nested complementary pair generation |
| TC-38 | `cfg` | `"ATTA"`, `"GCTA"`, `"ATG"` | `False`, `None` derivation | Non-complementary and odd-length rejection |
| TC-39 | `cfg` | All DNA strings length 0 to 6 | Matches `w + comp(rev(w))` | Exhaustive formal language verification |
| TC-40 | `pda` | `"AATT"` on both PDAs | `True`, empty final stack | Accepting computation and stack cleanup |
| TC-41 | `pda` | Self-expanding epsilon grammar | `PDAExecutionLimitExceeded` | Safeguard against unbounded epsilon loops |
| TC-42 | `mutations` | `"ATGGCCATTGTAATGGGCCGC"` vs `"...T"` | 1 substitution, `Silent` | Synonymous codon classification |
| TC-43 | `mutations` | `"ATGGCC"` vs `"ATGGTC"` | 1 substitution, `Missense` | Amino acid change (`Ala` -> `Val`) |
| TC-44 | `mutations` | `"ATGTAT"` vs `"ATGTAA"` | 1 substitution, `Nonsense` | Premature stop codon detection |
| TC-45 | `mutations` | 1bp insertion or deletion | `frameshift=True` | Frameshift detection for non-3x indels |
| TC-46 | `mutations` | `"ATGCCCATT"` vs `"ATGATT"` | 3 deletions, `frameshift=False` | In-frame 3-base deletion handling |
| TC-47 | `compare` | `"ATGC"` vs `"ATGG"`, `"ATGGC"` | Substitution, Insertion | Global edit distance comparison |
| TC-48 | `integration` | 200 random inputs across all models | Identical accept/reject | Cross-machine consistency verification |

---

## 3. Accuracy Results

- **Total tests run:** 108 (covering hundreds of parameterized `subTest` cases, including 250 random DFA cases, 200 random NFA cases, 200 cross-machine cases, and exhaustive CFG/PDA checks up to length 6)
- **Passed:** 108
- **Failed:** 0

Correctness was verified against independent reference implementations in `tests/helpers.py` (`str.find` in a loop and `re.finditer` with positive lookahead for overlapping matches), hand-verified biological examples from the standard codon table, formal mathematical properties (involution of reverse complement, `m + 1` DFA state count, `0 <= GC% <= 100`), and cross-machine agreement across DFA, NFA, Regex, Turing Machine, CFG, and PDA.

---

## 4. Efficiency Results

Measured on Windows with `time.perf_counter` using reproducible random sequences (`seed=315`):

| Machine | Input Size | Elapsed Time (s) |
|---|---:|---:|
| DFA | 1,000 | 0.000419 |
| NFA | 1,000 | 0.000975 |
| Regex | 1,000 | 0.000109 |
| DFA | 10,000 | 0.005356 |
| NFA | 10,000 | 0.012336 |
| Regex | 10,000 | 0.000444 |
| DFA | 100,000 | 0.043141 |
| NFA | 100,000 | 0.120749 |
| Regex | 100,000 | 0.004320 |
| DFA | 1,000,000 | 0.463802 |
| NFA | 1,000,000 | 1.379743 |
| Regex | 1,000,000 | 0.041006 |
| DFA build (50bp) | 50 | 0.000069 |
| Mutation align | 100 | 0.006371 |
| Mutation align | 300 | 0.057556 |
| Mutation align | 600 | 0.241092 |
| Turing Machine | 1,000 | 0.002735 |
| NFA (20 patterns) | 1,000 | 0.002407 |

**Scaling interpretation:** DFA, NFA, and Regex all scale linearly (`O(n)`) with sequence length: increasing input size 10x from 10,000 to 100,000 bases increased DFA time by ~8.1x (0.0054s to 0.0431s) and from 100,000 to 1,000,000 by ~10.7x (0.0431s to 0.4638s). Python's C-compiled `re` engine is the fastest in raw wall-clock time, pure-Python DFA is roughly 10x slower than `re`, and NFA is roughly 3x slower than DFA because it maintains active state sets at each step. Mutation alignment uses quadratic Needleman-Wunsch dynamic programming (`O(n * m)`), growing ~9x when sequence length triples from 100 to 300 bases, so it is intended for short gene segments rather than whole chromosomes.

---

## 5. Bugs or Limitations Found

1. **Turing Machine accepting at end of tape (fixed earlier):** In `models/turing.py`, `q{m}` originally transitioned to `REJECT` on the blank symbol `□`, causing exact matches at the end of a sequence (such as pattern `ATG` on sequence `ATG`) to be wrongly rejected. Adding `BLANK` to the accepting transitions on `q{m}` fixed this.
2. **Non-affine gap alignment on indels (documented limitation):** In `models/mutations.py`, `align_sequences` uses unit edit costs without an affine gap-open penalty. When a 3-base deletion occurs next to an identical base (such as `ATGGCCATT` vs `ATGATT`), the aligner can split the deletion into a 1-base gap plus a 2-base gap, which triggers a frameshift flag even though the net length change is a multiple of 3.
3. **UI-coupled code not directly unit-tested:** Widget state management, file upload handling, and `st.graphviz_chart` rendering inside `app.py` and `overview_page.py` depend on Streamlit's runtime (`st.session_state`) and cannot be tested with plain `unittest` without refactoring or using Streamlit's `AppTest` harness. All underlying pure functions (cleaning, models, mutations, and DOT/HTML diagram builders) are decoupled and tested directly.

---

## 6. Conclusion

We tested all core recognition models, input validators, DNA composition helpers, and mutation analysis functions across normal, edge, randomized, and large-scale inputs. We found that the DFA, NFA, Regex, Turing Machine, CFG, and PDA implementations agree with independent reference algorithms and with each other across hundreds of test cases, while scaling linearly up to one million nucleotides for finite-state and regex matching. We also documented how quadratic alignment behaves on indels and verified that error handling catches empty, malformed, and non-DNA inputs cleanly.
