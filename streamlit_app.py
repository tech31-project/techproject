"""The DNA Intelligence Lab on Streamlit.  Run:  streamlit run streamlit_app.py

Streamlit cannot serve /api routes, so the pages in lab/ run as one full-screen component: it sends
its waiting requests as the component value, and gets their answers back as an argument.
"""

import asyncio
import json
import logging
from pathlib import Path

import streamlit as st
import streamlit.components.v1 as components

import copilot
from server import MAX_BODY, VIEWS

_lab = components.declare_component("dna_lab", path=str(Path(__file__).parent / "lab"))


async def _chat(body):
    source, stream = await copilot.reply(body)
    return source, "".join([text async for text in stream])


def answer(name, body):
    """Answer one request the way server.py does: {status, body, source}."""
    try:
        if not isinstance(body, dict) or len(json.dumps(body)) > MAX_BODY:
            raise ValueError(f"That input is too large. The limit is {MAX_BODY:,} bytes.")
        if name == "copilot":
            source, text = asyncio.run(_chat(body))
            return {"status": 200, "body": text, "source": source}
        if name not in VIEWS:
            return {"status": 404, "body": json.dumps({"error": "Not found."})}
        return {"status": 200, "body": json.dumps(VIEWS[name](body))}
    except ValueError as error:
        return {"status": 422, "body": json.dumps({"error": str(error)})}
    except Exception:
        logging.exception("Lab request failed")
        return {"status": 500, "body": json.dumps({"error": "The server could not finish that request."})}


def main():
    st.set_page_config(page_title="DNA Intelligence Lab", page_icon="🧬", layout="wide")
    # The last rule stops Streamlit fading the whole lab while it works on an answer.
    st.markdown("<style>header, footer { display: none !important; } [data-testid=stApp] iframe "
                "{ position: fixed; inset: 0; z-index: 999; width: 100vw; height: 100dvh !important; border: 0; } "
                "[data-testid=stApp] * { opacity: 1 !important; }</style>",
                unsafe_allow_html=True)
    waiting = st.session_state.get("lab") or []
    answers = st.session_state.setdefault("answers", {})
    # Answers stay until the page stops asking, so a rerun never repeats a slow or paid request.
    for old in set(answers) - {r["id"] for r in waiting}:
        del answers[old]
    for r in waiting:
        if r["id"] not in answers:
            answers[r["id"]] = answer(r["name"], r["body"])
    _lab(answers=answers, key="lab", default=[])


if __name__ == "__main__":
    main()
