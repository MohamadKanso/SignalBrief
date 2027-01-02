# SignalBrief

Ask a company question, follow the sources as they arrive and download a brief with the evidence behind each point.

**[Ask a question](https://mohamadkanso.github.io/SignalBrief/)** · [Compare filings](https://mohamadkanso.github.io/SignalBrief/#desk) · [Read private notes](https://mohamadkanso.github.io/SignalBrief/archive.html)

Try **How exposed is NVIDIA to competition from AMD and custom AI chips?** Then ask **What do its margins tell us?**

[![SignalBrief research desk](docs/assets/signalbrief-preview.png)](https://mohamadkanso.github.io/SignalBrief/)

## AI research

1. Llama 3.3 70B selects the company, search terms and an optional peer.
2. The [research Worker](worker/index.mjs) requests [filing excerpts, background and news headlines](service/evidence.py) alongside the annual financials. Evidence streams to the browser as each lookup finishes.
3. A second model call analyses those records. The service drops claims with missing references or unmatched figures. Open **Inspect evidence** to read the inputs and **Run details** to see timings and unavailable sources.

Only enter public information. Cloudflare processes questions and follow-up context. Vercel receives company names, search terms and symbols. Sources include SEC reports, Wikipedia introductions and Google News headlines. Headlines cover titles only. Private companies may have little coverage. Matching a reference or figure does not guarantee the model interpreted it correctly. Check the original sources.

## Filing comparison

Start with NVIDIA and AMD, or search by company name or ticker. Press **Run analysis**. Switch between revenue, operating margin, net income and R&D. Open **Check figures and formulas** to see exact values, dates and XBRL tags. Download the brief as Markdown or JSON.

[![SignalBrief comparison with charts and filing links](docs/assets/signalbrief-app.png)](https://mohamadkanso.github.io/SignalBrief/)

Each financial lookup runs a [six-step Python graph](service/filings.py) on Vercel. It resolves the ticker, reads [SEC Company Facts](https://www.sec.gov/search-filings/edgar-application-programming-interfaces), selects the latest 10-K, aligns fiscal years, computes changes and writes a rules-based summary. The browser compares the results. **View LangGraph run details** shows the source time and measured step timings.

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

Preview the website with `python -m http.server 8000 --directory docs`. It calls the hosted research Worker and [filing API](service/api/brief.py). The API deploys from `service/` with `SEC_CONTACT` set in the deployment environment. Refresh the [SEC symbol directory](https://www.sec.gov/files/company_tickers.json) with `python scripts/directory.py path/to/company_tickers.json`.

## Notes and offline replay

The separate Notes reader searches pasted text locally or explores six historical earnings releases. Run `python -m streamlit run streamlit_app.py` to replay a **Notes** JSON export offline. Optional web search uses a local `TAVILY_API_KEY`. The public filing comparison requires no personal API key.

Install Node 20+ to include the browser and Python Notes parity test. Keep the copies of `archives.json` and `rules.json` in `src/signalbrief` and `docs/assets` together when editing the reader.

## Research service

Use Node 24. Run `cd worker && npm ci && npm test && npm run check` to test the research flow and check the Worker bundle without making model calls. Run `npm run deploy` from that directory with an authenticated Cloudflare account and Workers AI available. Set the allowed origin and Vercel endpoint in `worker/index.mjs` for your deployment and the Worker URL in `docs/assets/intelligence.js`. The portfolio serves the same `intelligence.js` and `intelligence.css` files.

The demo limits requests per visitor and per Cloudflare location. Source requests have individual deadlines. The browser stops waiting after 26 seconds. If analysis fails, the available evidence stays visible. The comparison works independently.
