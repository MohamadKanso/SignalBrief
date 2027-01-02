const endpoint = "https://signalbrief-research-api.vercel.app/api/brief?";
const $ = (s) => document.querySelector(s);
const node = (tag, text, cls) => {
  const n = document.createElement(tag);
  if (text != null) n.textContent = text;
  if (cls) n.className = cls;
  return n;
};
const inputs = [$("#first"), $("#second")];
const activity = $("#activity"),
  result = $("#result"),
  run = $("#run");
const metrics = [...document.querySelectorAll(".measures button")];
const regular = new Intl.NumberFormat("en-US", {
  maximumFractionDigits: 1,
  notation: "compact",
  style: "currency",
  currency: "USD",
});
const exact = new Intl.NumberFormat("en-US", {
  maximumFractionDigits: 0,
  style: "currency",
  currency: "USD",
});
const pct = (n) => (n == null ? "—" : n.toFixed(1) + "%");
const fmt = (n, key) =>
  n == null ? "—" : key === "margin" ? pct(n) : regular.format(n);
const dateText = (s) =>
  new Date(s).toLocaleDateString("en-GB", {
    day: "numeric",
    month: "short",
    year: "numeric",
    timeZone: "UTC",
  });
const isoTime = (s) =>
  new Date(s).toISOString().slice(0, 19).replace("T", " ") + " UTC";
let directory = {},
  rows = [],
  job,
  reports = [],
  metric = "revenue";
const lookup = (t) => (Object.hasOwn(directory, t) ? directory[t] : null);
async function get(query, controller) {
  const timer = setTimeout(() => controller.abort(), 25000);
  try {
    const response = await fetch(endpoint + query, {
      signal: controller.signal,
      cache: "no-store",
      referrerPolicy: "no-referrer",
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || "Could not load filings.");
    return data;
  } finally {
    clearTimeout(timer);
  }
}
function reset() {
  job?.abort();
  job = null;
  run.disabled = false;
  run.textContent = "Run analysis →";
  activity.replaceChildren();
  result.hidden = true;
  reports = [];
}
function describe(input) {
  const sym = input.value.trim().toUpperCase();
  input.parentNode.querySelector("small").textContent =
    lookup(sym)?.[1] ||
    (sym ? "Select a matching ticker" : "Leave blank for one company");
}
function choices(text) {
  const q = text.trim().toUpperCase();
  if (!q) return [];
  const matches = rows.filter(
    ([t, [, name]]) => t.startsWith(q) || name.toUpperCase().includes(q),
  );
  const score = ([t, [, name]]) =>
    t === q
      ? 0
      : name.toUpperCase().startsWith(q)
        ? 1
        : t.startsWith(q)
          ? 2
          : 3;
  return matches.sort((a, b) => score(a) - score(b)).slice(0, 7);
}
function hideMenus() {
  document.querySelectorAll(".options").forEach((n) => (n.hidden = true));
}
function suggest(input) {
  const list = input.nextElementSibling;
  list.replaceChildren();
  const found = choices(input.value);
  for (const [symbol, [, name]] of found) {
    const item = node("button");
    item.type = "button";
    item.append(node("b", symbol), node("span", name));
    item.onclick = () => {
      reset();
      input.value = symbol;
      describe(input);
      input.focus();
      hideMenus();
    };
    list.append(item);
  }
  list.hidden = !found.length;
}
inputs.forEach((input) => {
  const list = input.nextElementSibling;
  input.addEventListener("focus", () => {
    hideMenus();
    input.select();
  });
  input.oninput = () => {
    reset();
    describe(input);
    suggest(input);
  };
  input.parentNode.addEventListener("focusout", (event) => {
    if (!input.parentNode.contains(event.relatedTarget)) list.hidden = true;
  });
  list.onmousedown = (e) => e.preventDefault();
  input.parentNode.addEventListener("keydown", (e) => {
    if (e.key === "Escape") {
      list.hidden = true;
      input.focus();
    }
    if (!["ArrowDown", "ArrowUp"].includes(e.key)) return;
    e.preventDefault();
    if (list.hidden) suggest(input);
    const options = [input, ...list.children];
    const index = options.indexOf(document.activeElement);
    options[
      (index + (e.key === "ArrowDown" ? 1 : -1) + options.length) %
        options.length
    ].focus();
  });
});
document.addEventListener("click", (e) => {
  if (!e.target.closest(".pick")) hideMenus();
});
const ready = get("directory=1", new AbortController())
  .then((data) => {
    directory = data;
    rows = Object.entries(data);
    inputs.forEach(describe);
    if (inputs.includes(document.activeElement))
      suggest(document.activeElement);
  })
  .catch(() => {
    inputs.forEach(
      (i) =>
        (i.parentNode.querySelector("small").textContent =
          "Enter an exact ticker"),
    );
  });

function filingLink(text, url) {
  const a = node("a", text + " ↗");
  a.href = url;
  a.target = "_blank";
  a.rel = "noreferrer";
  return a;
}
function source(report) {
  const wrap = node("article");
  const { years, ticker, calculations: c } = report;
  const current = years.at(-1),
    prior = years.at(-2);
  wrap.append(
    node("h3", ticker + " · " + report.name),
    node("p", "Filed " + dateText(report.filed) + " · " + report.accession),
  );
  const actions = node("div", null, "actions");
  actions.append(
    filingLink("Open 10-K", report.link),
    filingLink("SEC facts", report.url),
  );
  wrap.append(actions);
  const details = node("details");
  details.append(node("summary", "Check figures and formulas"));
  const body = node("div", null, "proofbody");
  for (const year of years.slice().reverse()) {
    body.append(node("b", dateText(year.start) + " – " + dateText(year.end)));
    for (const [key, tag] of Object.entries(year.tags)) {
      body.append(node("div", tag), node("strong", exact.format(year[key])));
    }
  }
  body.append(
    node(
      "p",
      "Revenue growth = (" +
        exact.format(current.revenue) +
        " − " +
        exact.format(prior.revenue) +
        ") ÷ " +
        exact.format(prior.revenue) +
        " = " +
        c.growth.at(-1).toFixed(2) +
        "%",
    ),
  );
  if (current.operating != null)
    body.append(
      node(
        "p",
        "Operating margin = " +
          exact.format(current.operating) +
          " ÷ " +
          exact.format(current.revenue) +
          " = " +
          pct(c.margins.at(-1)),
      ),
    );
  details.append(body);
  wrap.append(details);
  return wrap;
}
function plot(key) {
  metric = key;
  const container = $("#viz");
  container.replaceChildren();
  metrics.forEach((b) =>
    b.setAttribute("aria-pressed", String(b.dataset.key === key)),
  );
  const points = reports.map((r) =>
    r.years.map((y, i) =>
      key === "margin" ? r.calculations.margins[i] : y[key],
    ),
  );
  const max = Math.max(...points.flat().map((x) => Math.abs(x))) || 1;
  reports.forEach((r, index) => {
    const card = node("article");
    card.append(node("h3", r.ticker));
    points[index].forEach((number, i) => {
      const row = node("div", null, "barline");
      const fill = node("span");
      fill.style.width = (Math.abs(number) / max) * 100 + "%";
      if (number < 0) fill.className = "negative";
      const track = node("div");
      track.append(fill);
      row.append(
        node("time", dateText(r.years[i].end)),
        track,
        node("strong", fmt(number, key)),
      );
      card.append(row);
    });
    card.append(node("p", r.summary));
    container.append(card);
  });
  if (points.flat().some((v) => v == null || v < 0)) {
    container.append(
      node(
        "small",
        "A dash means the filing lacks the selected measure. Bars show magnitude. Hatched bars indicate negative values.",
      ),
    );
  }
}
metrics.forEach((b) => (b.onclick = () => plot(b.dataset.key)));
function render() {
  const [a, b] = reports;
  $("#caption").textContent =
    reports.map((r) => r.ticker).join(" vs ") + " · Annual results";
  const growth = reports.map((r) => r.calculations.growth.at(-1));
  const diff = growth[0] - growth[1];
  const title = $("#finding"),
    context = $("#context");
  title.replaceChildren();
  if (!b) {
    title.textContent = a.summary;
    context.textContent =
      "Revenue changed by " +
      regular.format(a.calculations.revenue_change) +
      " in the year ended " +
      dateText(a.period_end) +
      ".";
  } else {
    const higher = diff > 0 ? a : b,
      lower = diff > 0 ? b : a;
    if (Math.abs(diff) < 0.05)
      title.textContent =
        "The companies reported nearly identical revenue growth.";
    else
      title.append(
        higher.ticker + "’s revenue growth exceeded " + lower.ticker + "’s by ",
        node("em", Math.abs(diff).toFixed(1) + " percentage points"),
        ".",
      );
    const margins = reports.map((r) => r.calculations.margins.at(-1));
    context.textContent = reports
      .map(
        (r, i) =>
          r.ticker +
          " reported " +
          growth[i].toFixed(2) +
          "%" +
          " revenue growth" +
          (margins[i] != null
            ? " and a " + pct(margins[i]) + " operating margin"
            : "") +
          " for the year ended " +
          dateText(r.period_end) +
          ".",
      )
      .join(" ");
  }
  plot("revenue");
  $("#details").replaceChildren(...reports.map(source));
  $("#trace").open = false;
  const traces = $("#trace div");
  traces.replaceChildren();
  for (const r of reports) {
    const section = node("article");
    section.append(
      node("h3", r.ticker + " · " + r.trace.length + " steps"),
      node(
        "p",
        "Source " +
          (r.cached ? "reused" : "fetched") +
          " · " +
          isoTime(r.retrieved),
      ),
      node("p", "Brief generated · " + isoTime(r.generated)),
    );
    for (const step of r.trace) {
      const row = node("div");
      row.append(
        node("span", step.step),
        node("span", step.ms.toFixed(2) + " ms"),
      );
      section.append(row);
    }
    traces.append(section);
  }
  result.hidden = false;
  result.focus({ preventScroll: true });
}
function download(kind) {
  const text = [
    "# SignalBrief · " + $("#caption").textContent,
    $("#finding").textContent,
    $("#context").textContent,
  ];
  for (const r of reports) {
    text.push(
      "## " + r.name,
      r.summary,
      "[10-K filed " +
        r.filed +
        "](" +
        r.link +
        ") · [SEC data](" +
        r.url +
        ")",
      "Source fetched " + isoTime(r.retrieved),
    );
    text.push(
      "| Year ended | Revenue | Operating income | Net income | R&D |\n|---|---:|---:|---:|---:|\n" +
        r.years
          .map(
            (y) =>
              "| " +
              [
                y.end,
                ...[y.revenue, y.operating, y.profit, y.research].map((n) =>
                  n == null ? "—" : exact.format(n),
                ),
              ].join(" | ") +
              " |",
          )
          .join("\n"),
    );
  }
  const link = node("a");
  const content =
    kind === "md"
      ? text.join("\n\n")
      : JSON.stringify(
          { finding: $("#finding").textContent, reports },
          null,
          2,
        );
  link.href = URL.createObjectURL(
    new Blob([content], {
      type: kind === "md" ? "text/markdown" : "application/json",
    }),
  );
  link.download =
    "signalbrief-" + reports.map((r) => r.ticker).join("-") + "." + kind;
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 30000);
}
$("#download").onclick = () => download("md");
$("#json").onclick = () => download("json");
function symbol(input) {
  const text = input.value.trim().toUpperCase();
  if (!text || lookup(text) || !rows.length) return text;
  const matches = choices(text);
  if (
    matches.length === 1 ||
    (matches[0]?.[1][1].toUpperCase().startsWith(text) &&
      !matches[1]?.[1][1].toUpperCase().startsWith(text))
  )
    return matches[0][0];
  return null;
}
async function execute() {
  reset();
  hideMenus();
  const token = new AbortController();
  job = token;
  run.disabled = true;
  run.textContent = "Analysing…";
  activity.textContent = "Matching company names…";
  await ready;
  if (job !== token) return;
  try {
    const values = inputs.map(symbol);
    if (!values[0] || values.includes(null))
      throw new Error("Choose a ticker from the company suggestions.");
    const symbols = values.filter(Boolean);
    if (
      symbols.length === 2 &&
      (symbols[0] === symbols[1] ||
        (rows.length && lookup(symbols[0])?.[0] === lookup(symbols[1])?.[0]))
    )
      throw new Error(
        "Choose two different companies or clear the second field.",
      );
    values.forEach((sym, i) => {
      inputs[i].value = sym;
      describe(inputs[i]);
    });
    const notices = [];
    activity.replaceChildren();
    for (const sym of symbols) {
      const line = node("div", sym + " · Reading SEC filings…", "pending");
      activity.append(line);
      try {
        const report = await get(
          "ticker=" + encodeURIComponent(sym) + "&v=2",
          token,
        );
        if (job !== token) return;
        if (report.ticker !== sym || !report.generated || !report.trace?.length)
          throw new Error("Unexpected filing response.");
        reports.push(report);
        line.className = "done";
        line.textContent =
          sym +
          " · " +
          report.years.length +
          " fiscal years · " +
          report.trace.length +
          " steps complete";
      } catch (error) {
        if (job !== token) return;
        line.className = "failed";
        line.textContent =
          sym +
          " · " +
          (error.name === "AbortError"
            ? "The request timed out. Retry the analysis."
            : error.message);
        notices.push(sym);
        if (token.signal.aborted) break;
      }
    }
    if (reports.length) {
      if (notices.length)
        activity.append(
          node("div", "Partial result. No peer comparison was calculated."),
        );
      render();
      activity.scrollIntoView({
        block: "start",
        behavior: matchMedia("(prefers-reduced-motion: reduce)").matches
          ? "instant"
          : "smooth",
      });
    }
  } catch (error) {
    if (job === token) activity.textContent = error.message;
  } finally {
    if (job === token) {
      job = null;
      run.disabled = false;
      run.textContent = "Run analysis →";
    }
  }
}
$("#companies").onsubmit = (e) => {
  e.preventDefault();
  execute();
};
document.querySelectorAll("[data-pair]").forEach(
  (b) =>
    (b.onclick = () => {
      b.dataset.pair.split(",").forEach((s, i) => {
        inputs[i].value = s;
        describe(inputs[i]);
      });
      execute();
    }),
);
