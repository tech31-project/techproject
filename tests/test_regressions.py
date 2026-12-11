"""Regression tests from the QA audit: API errors, DFA steps, mutations, Copilot answers and colour contrast."""

import asyncio
import random
import re
from pathlib import Path

import pytest
from starlette.testclient import TestClient

import copilot
import lab_api
import server
from models.mutations import align_sequences, codon_changes_via_automata

client = TestClient(server.app, base_url="http://127.0.0.1")
HBB = "ATGGTGCATCTGACTCCTGAGGAGAAGTCTGCCGTTACTGCCCTGTGGGGCAAGGTGAAC"
SICKLE = HBB[:19] + "T" + HBB[20:]


# ---- API
@pytest.mark.parametrize("name, body", [
    ("analyze", {"sequence": "ATGC"}), ("compare", {"reference": HBB, "sample": SICKLE}),
    ("model", {"kind": "dfa", "sequence": HBB, "pattern": "CTG"}), ("report", {"sequence": HBB}),
])
def test_valid_json_succeeds(name, body):
    response = client.post(f"/api/{name}", json=body)
    assert response.status_code == 200 and "error" not in response.json()


@pytest.mark.parametrize("path", ["analyze", "compare", "model", "report", "copilot"])
@pytest.mark.parametrize("content, kind, status", [
    ("{}", "text/plain", 415), ("", "application/json", 400), ("{bad", "application/json", 400),
    ("[1]", "application/json", 400), ("[" * 100_000, "application/json", 400),
    ('{"a":"' + "A" * 200_001 + '"}', "application/json", 413), ("{}", "application/json", 422),
])
def test_malformed_requests_get_a_deliberate_error(path, content, kind, status):
    response = client.post(f"/api/{path}", content=content, headers={"Content-Type": kind})
    assert response.status_code == status
    assert response.json()["error"]


def test_comparison_errors_name_the_wrong_box():
    for body, word in [({"reference": "", "sample": "A"}, "Reference"), ({"reference": "A", "sample": "AX"}, "Sample")]:
        response = client.post("/api/compare", json=body)
        assert response.status_code == 422 and response.json()["error"].startswith(word)


# ---- DFA
@pytest.mark.parametrize("pattern", ["CTG", "AAA", "ATAT", "G"])
def test_dfa_view_follows_the_definition(pattern):
    """State k must be the longest prefix of the pattern that ends the text read so far."""
    rng = random.Random(3)
    text = "".join(rng.choice("ATGC") for _ in range(120)) + pattern + "T"
    view = lab_api.model_view({"kind": "dfa", "sequence": text, "pattern": pattern})
    diagram = {(e["from"], e["to"]) for e in view["edges"]}
    for i, step in enumerate(view["steps"]):
        state = max(k for k in range(len(pattern) + 1) if text[:i].endswith(pattern[:k]))
        assert step["nodes"] == [f"q{state}"] and step["pos"] == i - 1
        assert all(tuple(e) in diagram for e in step["edges"])
        if i:
            (source, target), = step["edges"]
            assert ("self-loop" in step["text"]) == (source == target)
            assert ("accepting state" in step["text"].split(" The input")[0]) == (state == len(pattern))
    assert view["steps"][-1]["text"].rsplit("The input is finished. ", 1)[1].startswith(f"Accepted: {pattern} was found at position")


def test_dfa_explains_rejection():
    view = lab_api.model_view({"kind": "dfa", "sequence": "AAAA", "pattern": "CTG"})
    assert not view["accepted"] and "Rejected" in view["steps"][-1]["text"]


# ---- mutations
CASES = {
    "identical": (HBB, HBB, (0, 0, 0)),
    "substitution": (HBB, SICKLE, (1, 0, 0)),
    "insertion": (HBB, HBB[:21] + "C" + HBB[21:], (0, 1, 0)),
    "deletion": (HBB, HBB[:15] + HBB[18:], (0, 0, 3)),
    "mixed": (HBB, HBB[:8] + "G" + HBB[9:24] + "TA" + HBB[24:40] + HBB[41:], (1, 2, 1)),
    "several substitutions": ("ATGCATGCATGC", "TTGCATCCATGA", (3, 0, 0)),
    "consecutive insertions": ("ATGCCC", "ATGTTTTCCC", (0, 4, 0)),
    "consecutive deletions": ("ATGTTTTCCC", "ATGCCC", (0, 0, 4)),
    "single base": ("A", "T", (1, 0, 0)),
    "very different lengths": ("A", "AAAA", (0, 3, 0)),
}


@pytest.mark.parametrize("name", CASES)
def test_mutation_scenarios(name):
    reference, sample, expected = CASES[name]
    r = lab_api.compare_view({"reference": reference, "sample": sample})
    assert tuple(r["counts"][k] for k in ("Substitution", "Insertion", "Deletion")) == expected
    assert r["identity"] == round(100 * (1 - sum(expected) / len(r["ref_aligned"])), 1)
    for e in r["edits"]:  # every reported position must hold the reported letter
        if e["reference"] != "-":
            assert reference[e["ref_pos"] - 1] == e["reference"]
        if e["sample"] != "-":
            assert sample[e["sample_pos"] - 1] == e["sample"]


def _edit_distance(a, b):
    row = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        last, row[0] = row[0], i
        for j, y in enumerate(b, 1):
            last, row[j] = row[j], min(row[j] + 1, row[j - 1] + 1, last + (x != y))
    return row[-1]


def test_alignment_is_optimal_on_random_pairs():
    rng = random.Random(7)
    for _ in range(300):
        a, b = ("".join(rng.choice("ATGC") for _ in range(rng.randint(1, 14))) for _ in range(2))
        x, y = align_sequences(a, b)
        assert (x.replace("-", ""), y.replace("-", "")) == (a, b) and len(x) == len(y)
        assert sum(p != q for p, q in zip(x, y)) == _edit_distance(a, b)


@pytest.mark.parametrize("body", [{"reference": "", "sample": "A"}, {"reference": "A", "sample": "  "}, {}])
def test_empty_sequences_are_refused(body):
    with pytest.raises(ValueError):
        lab_api.compare_view(body)


def test_a_codon_that_only_moved_is_not_lost_or_gained():
    moved = codon_changes_via_automata("ATGCCCTAAGGG", "ATGCCCCCCTAAGGG")["TAA"]
    assert moved == {"in_reference": [7], "in_sample": [10], "lost": [], "gained": []}
    assert codon_changes_via_automata("ATGTAAGGG", "ATGTACGGG")["TAA"]["lost"] == [4]


# ---- Copilot
def _ask(question, context):
    async def run():
        source, stream = await copilot.reply({"messages": [{"role": "user", "content": question}], "context": context})
        return source, "".join([t async for t in stream])
    return asyncio.run(run())


def _claude(monkeypatch, *parts):
    async def fake(messages):
        for part in parts:
            if isinstance(part, Exception):
                raise part
            yield part
    monkeypatch.setattr(copilot, "_claude", fake)


@pytest.mark.parametrize("parts", [(RuntimeError("no key"),), ()], ids=["failure", "empty answer"])
def test_local_copilot_gives_a_complete_explanation(monkeypatch, parts):
    _claude(monkeypatch, *parts)
    source, text = _ask("Explain the differences you found", {"reference": HBB, "sample": SICKLE})
    assert source == "local"
    assert "position 20 reads A; the sample reads T" in text
    assert "not automatically a harmful or disease-causing mutation" in text
    assert re.search(r"[.!?]$", text.strip())


def test_interrupted_claude_answer_says_so(monkeypatch):
    _claude(monkeypatch, "One letter is", RuntimeError("dropped"))
    source, text = _ask("Explain", {})
    assert source == "claude" and "incomplete" in text


# ---- colour contrast, read from the stylesheet itself
def _tokens(block):
    return dict(re.findall(r"--([\w-]+):\s*([^;]+);", block))


def _hex(tokens, name):
    value = tokens[name].strip()
    while value.startswith("var("):
        value = tokens[value[6:-1]].strip()
    return value


def _contrast(a, b):
    def light(h):
        c = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
        return sum(w * (v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4) for w, v in zip((.2126, .7152, .0722), c))
    x, y = sorted((light(a), light(b)), reverse=True)
    return (x + .05) / (y + .05)


def test_colours_meet_wcag_aa():
    css = (Path(__file__).parent.parent / "lab" / "styles.css").read_text(encoding="utf8")
    tokens = _tokens(re.search(r":root \{(.*?)\n\}", css, re.S)[1])
    for ground in ("bg", "surface", "field"):
        for ink in ("text", "soft", "accent", "link", "pick", "sub", "del", "ins", "base-a", "base-t", "base-g", "base-c"):
            assert _contrast(_hex(tokens, ink), _hex(tokens, ground)) >= 4.5, (ink, ground)
    assert _contrast(_hex(tokens, "btn-text"), _hex(tokens, "btn-bg")) >= 4.5
