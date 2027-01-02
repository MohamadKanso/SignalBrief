# SignalBrief

Compare two companies using their annual SEC filings. See whose revenue grew faster, how operating margins changed and which figures support the result.

**[Run a comparison](https://mohamadkanso.github.io/SignalBrief/)** · [Method](https://mohamadkanso.github.io/SignalBrief/process.html) · [Search your notes](https://mohamadkanso.github.io/SignalBrief/archive.html)

Start with NVIDIA and AMD, or search by company name or ticker. Press **Run analysis**. Switch between revenue, operating margin, net income and R&D. Open **Check figures and formulas** to see exact values, dates and XBRL tags. Download the brief as Markdown or JSON.

[![SignalBrief comparison with charts and filing links](docs/assets/signalbrief-app.png)](https://mohamadkanso.github.io/SignalBrief/)

## What runs

Every company lookup runs a [six-step Python graph](service/filings.py) on Vercel. It resolves the ticker, reads [SEC Company Facts](https://www.sec.gov/search-filings/edgar-application-programming-interfaces), selects the latest 10-K, aligns fiscal years, computes changes and writes a rules-based summary. The browser compares the results. **View LangGraph run details** shows the source time and measured step timings.

The service can reuse SEC inputs for 15 minutes. It requires two consecutive full years of USD revenue under one US GAAP tag in the same annual filing. Missing operating income means no margin. Figures may cover different fiscal calendars. Growth differences use unrounded values.

## Run locally

Use Python 3.10+ in a virtual environment.

```sh
git clone https://github.com/MohamadKanso/SignalBrief.git
cd SignalBrief
python -m pip install -e ".[dev]"
python -m pytest -q
```

For a filing lookup, set `SEC_CONTACT` to your contact email for the SEC user agent. Follow the [SEC access guidance](https://www.sec.gov/search-filings/edgar-search-assistance/accessing-edgar-data).

```sh
python -c 'from service.filings import run; print(run("AAPL")["summary"])'
```

Preview the website with `python -m http.server 8000 --directory docs`. It calls the hosted [read-only API](service/api/brief.py). The API deploys from `service/` with `SEC_CONTACT` set in the deployment environment. Refresh the [SEC symbol directory](https://www.sec.gov/files/company_tickers.json) with `python scripts/directory.py path/to/company_tickers.json`.

## Notes and offline replay

The separate Notes reader searches pasted text locally or explores six historical earnings releases. Run `python -m streamlit run streamlit_app.py` to replay a **Notes** JSON export offline. Optional web search uses a local `TAVILY_API_KEY`. The public filing comparison requires no personal API key.

Install Node 20+ to include the browser and Python Notes parity test. Keep the copies of `archives.json` and `rules.json` in `src/signalbrief` and `docs/assets` together when editing the reader.
