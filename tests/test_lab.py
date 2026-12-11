"""Checks for the web API views, the Thompson search engine, and the copilot."""

import asyncio
import itertools
import re

import pytest

import copilot
import lab_api
from models.regex_nfa import RegexSyntaxError, regex_to_thompson_nfa, thompson_scan

HBB = "ATGGTGCATCTGACTCCTGAGGAGAAGTCTGCCGTTACTGCCCTGTGGGGCAAGGTGAAC"
SICKLE = HBB[:19] + "T" + HBB[20:]


def test_hbb_example_is_one_missense_substitution():
    r = lab_api.compare_view({"reference": HBB, "sample": SICKLE})
    assert len(r["edits"]) == 1
    e = r["edits"][0]
    assert (e["type"], e["ref_pos"], e["column"], e["effect"]) == ("Substitution", 20, 19, "Missense")
    assert e["codon"] == "GAG (Glu) -> GTG (Val)"


def test_edit_columns_point_at_their_own_differences():
    r = lab_api.compare_view({"reference": "ATGCCTGAGGAGAAG", "sample": "ATGCTGAAGGAGTTAAG"})
    assert len(r["edits"]) == sum(x != y for x, y in zip(r["ref_aligned"], r["sam_aligned"]))
    for e in r["edits"]:
        assert (r["ref_aligned"][e["column"]], r["sam_aligned"][e["column"]]) == (e["reference"], e["sample"])


def test_analysis_numbers():
    r = lab_api.analyze_view({"sequence": "ATGCGTAC"})
    assert (r["length"], r["gc"], r["reverse_complement"]) == (8, 50.0, "GTACGCAT")
    assert lab_api.analyze_view({"sequence": "A"})["gc_track"] == [[1, 0.0]]


@pytest.mark.parametrize("body", [{"sequence": "ATGX"}, {"sequence": ""}, {"sequence": 5}, {},
                                  {"sequence": "A" * (lab_api.MAX_ANALYZE + 1)}])
def test_analysis_rejects_bad_input(body):
    with pytest.raises(ValueError):
        lab_api.analyze_view(body)


@pytest.mark.parametrize("expr", ["ATG|TAA", "A+", "A[TG]*C", "(AT){2}", "G.C", "[^A]T?", "A{1,2}"])
def test_thompson_search_agrees_with_re(expr):
    # These expressions match the same spans under re's leftmost-first and our leftmost-longest rule.
    for letters in itertools.product("ATGC", repeat=5):
        text = "".join(letters)
        ours, _ = thompson_scan(regex_to_thompson_nfa(expr), text)
        theirs = [(m.start() + 1, m.end()) for m in re.finditer(expr, text) if m.group()]
        assert [(m["start"], m["end"]) for m in ours] == theirs, (expr, text)


@pytest.mark.parametrize("expr", ["^ATG", "[A-T]", "((A{99}){99}){99}", "A{99999999999}", "A{0,9999}", "(", ""])
def test_unsupported_or_huge_regex_is_rejected(expr):
    with pytest.raises(RegexSyntaxError):
        thompson_scan(regex_to_thompson_nfa(expr), "ATG")


@pytest.mark.parametrize("body,accepted", [
    ({"kind": "dfa", "sequence": "CCATG", "pattern": "ATG"}, True),
    ({"kind": "nfa", "sequence": "CCATGTAA", "pattern": "ATG, TAA"}, True),
    ({"kind": "regex", "sequence": "CCAAA", "pattern": "A+"}, True),
    ({"kind": "tm", "sequence": "CCATG", "pattern": "ATG"}, True),
    ({"kind": "tm", "sequence": "CCCC", "pattern": "ATG"}, False),
    ({"kind": "cfg", "sequence": "AATT"}, True),
    ({"kind": "cfg", "sequence": "AATG"}, False),
    ({"kind": "cfg", "sequence": "AATG", "grammar": "basic"}, True),
    ({"kind": "pda", "sequence": "GAATTC"}, True),
    ({"kind": "pda", "sequence": "GAATTA"}, False),
    ({"kind": "pda", "sequence": "A"}, False),
    ({"kind": "pda", "sequence": "GAATT"}, False),
    ({"kind": "pda", "sequence": "ATA"}, False),
])
def test_models_run_and_steps_reference_real_nodes(body, accepted):
    r = lab_api.model_view(body)
    assert r["accepted"] is accepted
    ids = {n["id"] for n in r["nodes"]}
    assert len(ids) == len(r["nodes"])
    edges = {(e["from"], e["to"]) for e in r["edges"]}
    for s in r["steps"]:
        assert set(s["nodes"]) <= ids
        assert {tuple(e) for e in s["edges"]} <= edges


def test_pda_replays_every_rejected_short_sequence():
    for n in range(1, 6):
        for letters in itertools.product("ATGC", repeat=n):
            assert lab_api.model_view({"kind": "pda", "sequence": "".join(letters)})["steps"]


def test_model_rejects_unknown_kind():
    for kind in ("nope", None, []):
        with pytest.raises(ValueError):
            lab_api.model_view({"kind": kind, "sequence": "A"})


def test_report_contains_real_results_and_disclaimer():
    md = lab_api.report_view({"sequence": HBB, "reference": HBB, "sample": SICKLE})["markdown"]
    assert "Substitutions: 1" in md and "not a clinical test" in md
    with pytest.raises(ValueError):
        lab_api.report_view({})


async def _ask(question, context=None):
    source, stream = await copilot.reply({"messages": [{"role": "user", "content": question}], "context": context})
    return source, "".join([t async for t in stream])


@pytest.fixture
def no_claude(monkeypatch):
    async def broken(messages):
        raise RuntimeError("no credentials")
        yield
    monkeypatch.setattr(copilot, "_claude", broken)


def test_copilot_falls_back_and_uses_real_results(no_claude):
    source, text = asyncio.run(_ask("Explain the differences in my result", {"reference": HBB, "sample": SICKLE}))
    assert source == "local"
    assert "1 difference (" in text and "GAG (Glu) -> GTG (Val)" in text


def test_copilot_refuses_diagnosis_locally(no_claude):
    _, text = asyncio.run(_ask("Do I have a disease?", {"reference": HBB, "sample": SICKLE}))
    assert "cannot answer" in text


@pytest.mark.parametrize("context", [None, {"reference": HBB, "sample": SICKLE}])
def test_copilot_turns_away_unrelated_messages_locally(no_claude, context):
    for q in ("Hello", "How are you?", "How are you this morning?", "What is the current weather?", "My name is Sam",
              "Tell me a joke", "Help me write a poem", "Is my cat happy in general?"):
        assert asyncio.run(_ask(q, context))[1] == copilot.OUT_OF_CONTEXT, q
    for q in ("What is GC content?", "How does a DFA find a pattern?", "Explain my last model run", "Summarise my analysis",
              "Explain the differences you found", "What can you do?", "Help", "What is a gene?", "Find ATG", "explain this"):
        assert asyncio.run(_ask(q, context))[1] != copilot.OUT_OF_CONTEXT, q


def test_copilot_sends_claude_the_recomputed_state(monkeypatch):
    sent = {}

    async def fake(messages):
        sent["last"] = messages[-1]["content"]
        yield "ok"
    monkeypatch.setattr(copilot, "_claude", fake)
    source, text = asyncio.run(_ask("hi", {"reference": HBB, "sample": SICKLE, "edits": ["invented"]}))
    assert (source, text) == ("claude", "ok")
    assert "position 20" in sent["last"] and "invented" not in sent["last"]


def test_streamlit_answers_like_the_web_server():
    import json
    import streamlit_app
    good = streamlit_app.answer("compare", {"reference": HBB, "sample": SICKLE})
    assert good["status"] == 200 and json.loads(good["body"]) == json.loads(json.dumps(lab_api.compare_view({"reference": HBB, "sample": SICKLE})))
    bad = streamlit_app.answer("analyze", {"sequence": "ATX"})
    assert bad["status"] == 422 and json.loads(bad["body"])["error"]
    assert streamlit_app.answer("nope", {})["status"] == 404
    assert streamlit_app.answer("analyze", {"sequence": "A" * 300_000})["status"] == 422
