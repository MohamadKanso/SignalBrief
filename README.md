# SignalBrief

Compare earnings across quarters or find figures in your own notes. Each result shows the sentence behind it, with a link to the original release for archived reports.

**[Open the interactive demo](https://mohamadkanso.github.io/SignalBrief/)** · [How it works](https://mohamadkanso.github.io/SignalBrief/process.html)

Start with **NVIDIA**. Compare data center revenue with **Data center growth**. Remove a quarter and watch the calculation update. Select a bar to jump to its evidence.

[![SignalBrief showing a quarterly comparison and the research controls](docs/assets/signalbrief-preview.png)](https://mohamadkanso.github.io/SignalBrief/)

## What runs where

- **Browser** — Search notes from six [2025 earnings releases](src/signalbrief/archives.json) or paste your own text. The JavaScript reader runs in the tab. No key or sign-in required.
- **Python** — Run the six-stage LangGraph workflow, inspect its trace and replay saved sources offline. Optional live web search uses Tavily.

Both readers use the same [matching rules](src/signalbrief/rules.json). They look for keywords in a sentence with the title as context. Try shorter phrases if nothing matches. The archive contains paraphrased notes. Open the linked reports to check the original wording.

## Run locally

Use Python 3.10 or newer in a virtual environment.

```sh
git clone https://github.com/MohamadKanso/SignalBrief.git
cd SignalBrief
python -m pip install -e ".[dev]"
python -m streamlit run streamlit_app.py
```

Choose **Replay** and upload a JSON file from the demo. The app reads the saved sources and reruns the question. Exports include your source text.

For live search, set `TAVILY_API_KEY` in a local `.env` file and select **Live search**. Each run sends three queries to Tavily. Failed searches show a warning or stop the run. Archive data stays separate.

## Under the hood

[LangGraph](src/signalbrief/graph.py) plans queries, gathers sources, retrieves passages, extracts figures, flags language cues and writes a brief. [Pydantic](src/signalbrief/models.py) checks each cited passage against its character offsets in the saved source. Only matching archive measures with the same units get a trend calculation. Language cues are simple keyword matches.

```python
from signalbrief import run_briefing

brief = run_briefing("Azure growth", archive="Microsoft")
print(brief.executive_summary)
print(brief.metrics[-1].evidence.quote)
```

## Development

Run `python -m pytest -q` and `ruff check .`. Install Node 20+ to include the [browser and Python comparison test](tests/test_browser.py). Preview the website with `python -m http.server 8000 --directory docs`. If you edit `archives.json` or `rules.json` in `src/signalbrief`, copy the updated file to `docs/assets` before testing.
