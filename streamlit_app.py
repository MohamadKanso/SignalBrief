"""Local workbench. No network search until the live form is submitted."""

import streamlit as st
from dotenv import load_dotenv

from signalbrief import run_briefing
from signalbrief.models import SourceDocument
from signalbrief.replay import read_inputs
from signalbrief.search import archives

load_dotenv()
st.set_page_config(page_title="SignalBrief", page_icon="assets/favicon.svg")
st.title("SignalBrief")
mode = st.radio("Source", [*archives(), "Your text", "Replay", "Live search"], horizontal=True)
opts = {}
default = {
    "NVIDIA": "How did data center revenue change?",
    "Microsoft": "How did Azure growth change?",
}.get(mode, "")
if mode == "Replay":
    upload = st.file_uploader("Open a SignalBrief JSON export", type="json")
    if not upload:
        st.stop()
    try:
        default, opts = read_inputs(upload.getvalue())
    except ValueError as err:
        st.error(str(err))
        st.stop()
elif mode == "Your text":
    text = st.text_area("Paste research notes", max_chars=20000)
elif mode == "Live search":
    st.caption(
        "Running sends three queries to Tavily using your local API key. Use short keywords."
    )
    opts = {"live": True}
else:
    st.caption("Three quarters of research notes from 2025 earnings releases.")
    opts = {"archive": mode}

topic = st.text_input(
    "Question or keywords",
    default,
    max_chars=300,
    key=mode + (upload.file_id if mode == "Replay" else ""),
)
signature = (
    mode,
    topic,
    text if mode == "Your text" else upload.file_id if mode == "Replay" else "",
)
if st.button("Run brief", type="primary"):
    st.session_state.pop("result", None)
    if mode == "Your text":
        if not text.strip():
            st.error("Paste some text first.")
            st.stop()
        opts = {
            "sources": [
                SourceDocument(title="Your text", url="https://local.invalid/notes", content=text)
            ]
        }
    try:
        with st.spinner("Checking the evidence…"):
            st.session_state.result = (signature, run_briefing(topic, **opts))
    except ValueError as err:
        st.error(str(err))
        st.stop()

if "result" not in st.session_state or st.session_state.result[0] != signature:
    st.stop()
brief = st.session_state.result[1]
for warning in brief.warnings:
    st.warning(warning)
st.subheader("Brief")
st.text(brief.executive_summary)
for fact in brief.key_facts:
    st.divider()
    st.text(fact.evidence.source_title)
    st.text(fact.fact)
    if brief.mode == "archive" or brief.mode == "live":
        st.link_button("Open source", str(fact.evidence.source_url))
with st.expander("Figures and language cues"):
    st.caption("Keyword matches only. These cues do not predict performance.")
    for metric in brief.metrics:
        st.text(f"{metric.source_title} · {metric.value}")
    for signal in brief.risks + brief.opportunities:
        st.text(f"{signal.title} · {signal.rationale}")
with st.expander("Saved source text and run details"):
    for doc in brief.sources:
        st.text(doc.title)
        st.text(doc.content)
    for event in brief.agent_events:
        st.text(f"{event.agent} · {event.detail} · {event.latency_ms} ms")
st.download_button(
    "Download brief and sources",
    brief.model_dump_json(indent=2),
    "signalbrief.json",
    "application/json",
)
