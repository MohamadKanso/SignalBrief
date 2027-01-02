// Shared by the research desk and the portfolio. No remote request before submit.
const endpoint =
  "https://signalbrief-research.kansolifeos.workers.dev/research";
const suggestions = [
  [
    "NVIDIA · Competition",
    "How exposed is NVIDIA to competition from AMD and custom AI chips?",
  ],
  [
    "Apple · Margins",
    "Has Apple improved its operating margin as revenue has grown?",
  ],
  ["OpenAI · Partnerships", "How dependent is OpenAI on Microsoft?"],
];
const sections = {
  answer: "Bottom line",
  drivers: "What drives it",
  risk: "What could go wrong",
  watch: "What to watch",
};
function el(tag, text, cls) {
  const node = document.createElement(tag);
  if (text) node.textContent = text;
  if (cls) node.className = cls;
  return node;
}
const seconds = (ms) => (ms / 1000).toFixed(1) + "s";
function link(row, full) {
  const a = el(
    "a",
    full ? "[" + row.id + "] " + row.title + " ↗" : "[" + row.id + "]",
  );
  a.href = row.url;
  a.target = "_blank";
  a.rel = "noopener noreferrer";
  a.title = row.kind + " · " + row.title + " · " + row.text;
  a.setAttribute(
    "aria-label",
    "Source " + row.id + " · " + row.title + " (opens in new tab)",
  );
  return a;
}
function chart(row) {
  const box = el("div", null, "chart");
  const title = el("div", row.title + " · Annual revenue · USD");
  title.append(" ", link(row, false));
  box.append(title);
  const max = Math.max(...row.series.map((y) => y.revenue));
  for (const year of row.series) {
    const bar = el("div", null, "bar"),
      b = el("i");
    b.style.width = (100 * year.revenue) / max + "%";
    const track = el("div");
    track.append(b);
    bar.append(
      el("span", year.end),
      track,
      el(
        "span",
        new Intl.NumberFormat("en-US", {
          notation: "compact",
          style: "currency",
          currency: "USD",
          maximumFractionDigits: 2,
        }).format(year.revenue),
      ),
    );
    box.append(bar);
  }
  const margins = row.series.map((y) =>
    y.margin == null ? "—" : y.margin.toFixed(1) + "%",
  );
  if (row.series.some((y) => y.margin != null))
    box.append(
      el("small", "Operating margin · " + margins.join(" → "), "margins"),
    );
  return box;
}
function download(question, event, rows) {
  const lines = ["SignalBrief", question, event.model + " · " + event.created];
  for (const [key, label] of Object.entries(sections)) {
    const item = event.report[key];
    if (item)
      lines.push(
        label +
          "\n" +
          item.text +
          " " +
          item.refs.map((i) => "[" + i + "]").join(" "),
      );
  }
  if (event.report.gap) lines.push("Evidence gap\n" + event.report.gap);
  lines.push("Sources");
  for (const row of rows)
    lines.push(
      "[" +
        row.id +
        "] " +
        row.title +
        " · " +
        row.kind +
        " " +
        row.date +
        "\n" +
        row.text +
        "\n" +
        row.url,
    );
  lines.push(
    "AI-generated research. Verify claims against the original sources.",
  );
  const a = el("a");
  a.href = URL.createObjectURL(
    new Blob([lines.join("\n\n")], { type: "text/plain;charset=utf-8" }),
  );
  a.download = "SignalBrief-" + event.created.slice(0, 10) + ".txt";
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 5000);
}
async function stream(payload, signal, receive) {
  const res = await fetch(endpoint, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
    signal,
    redirect: "error",
    credentials: "omit",
  });
  if (!res.ok)
    throw new Error(
      res.status === 429
        ? "Too many requests. Please try again in a minute."
        : "The research desk is busy. Try again shortly.",
    );
  const reader = res.body.getReader(),
    decoder = new TextDecoder();
  let buffer = "",
    done = false;
  while (!done) {
    const chunk = await reader.read();
    done = chunk.done;
    buffer += decoder.decode(chunk.value, { stream: !done });
    const lines = buffer.split("\n");
    buffer = lines.pop();
    for (const line of lines) if (line.trim()) receive(JSON.parse(line));
  }
  if (buffer.trim()) receive(JSON.parse(buffer));
}
class SignalDesk extends HTMLElement {
  connectedCallback() {
    if (this.shadowRoot) return;
    const ui = this.attachShadow({ mode: "open" });
    const css = el("link");
    css.rel = "stylesheet";
    css.href = new URL("intelligence.css", import.meta.url).href;
    ui.innerHTML =
      '<form><div class="input"><label for="q">Research question</label><textarea id="q" rows="2" minlength="4" maxlength="400" required placeholder="Ask about a company, its performance or its competitors"></textarea><button class="run">Research →</button></div><div class="examples"></div><small>Use public information only. Questions go to a hosted AI model.</small></form><div class="status" role="status"></div><section hidden><div class="record"></div><article></article><div class="lead"></div><details hidden><summary></summary><div class="sources"></div></details><div class="trace"></div><div class="actions"></div></section>';
    ui.prepend(css);
    const $ = (s) => ui.querySelector(s),
      form = $("form"),
      q = $("textarea"),
      run = $(".run"),
      examples = $(".examples"),
      status = $(".status"),
      body = $("section"),
      article = $("article"),
      sources = $(".sources"),
      record = $(".record"),
      trace = $(".trace"),
      actions = $(".actions"),
      lead = $(".lead");
    let previous = "",
      controller;
    function button(name, fn) {
      const b = el("button", name);
      b.type = "button";
      b.onclick = fn;
      return b;
    }
    function reset(value = "") {
      previous = "";
      q.value = value;
      $("label").textContent = "Research question";
      body.hidden = true;
      status.replaceChildren();
      examples.hidden = false;
      q.focus();
    }
    for (const [label, value] of suggestions)
      examples.append(button(label, () => reset(value)));
    q.value = suggestions[0][1];
    q.onkeydown = (e) => {
      if (e.key === "Enter" && !e.shiftKey && !e.isComposing) {
        e.preventDefault();
        if (!controller) form.requestSubmit();
      }
    };
    run.onclick = (e) => {
      if (controller) {
        e.preventDefault();
        controller.abort();
      }
    };
    form.onsubmit = async (e) => {
      e.preventDefault();
      const question = q.value.trim();
      if (controller || question.length < 4) {
        status.textContent = "Add a company and a question.";
        return;
      }
      controller = new AbortController();
      const timeout = setTimeout(() => controller?.abort("timeout"), 26000);
      q.readOnly = true;
      run.textContent = "Cancel";
      examples.hidden = true;
      status.className = "status busy";
      status.textContent = "Connecting to the research desk…";
      body.hidden = false;
      if (form.getBoundingClientRect().bottom > innerHeight * 0.55)
        form.scrollIntoView({
          block: "start",
          behavior: matchMedia("(prefers-reduced-motion: reduce)").matches
            ? "instant"
            : "smooth",
        });
      for (const box of [sources, article, trace, record, lead, actions])
        box.replaceChildren();
      $("details").hidden = true;
      $("details").open = false;
      const rows = [],
        steps = [];
      let final,
        company = "";
      function receive(event) {
        const { ms } = event;
        if (event.event === "error") throw new Error(event.message);
        if (event.event === "planning")
          status.textContent = "Identifying companies and search terms…";
        if (event.event === "search") {
          company = event.plan.company;
          status.textContent = "Researching " + company + "…";
          steps.push("Research plan · " + seconds(ms));
        }
        if (event.event === "source") {
          const row = event.source;
          rows.push(row);
          const box = el("div", null, "source");
          box.append(
            link(row, true),
            el("small", row.kind + (row.date ? " · " + row.date : "")),
            el("p", row.text),
          );
          sources.append(box);
          $("details").hidden = false;
          $("summary").textContent = "Inspect evidence (" + rows.length + ")";
          if (
            rows.length === 1 ||
            (row.kind === "Financials" && !lead.querySelector(".chart"))
          ) {
            lead.replaceChildren();
            if (row.series) lead.append(chart(row));
            else {
              lead.append(
                link(row, true),
                el(
                  "p",
                  row.text.slice(0, 215) + (row.text.length > 215 ? "…" : ""),
                ),
              );
            }
          }
        }
        if (event.event === "step") {
          steps.push(
            event.label + " · " + (event.count ? seconds(ms) : "unavailable"),
          );
          trace.replaceChildren(el("small", steps.join("   /   ")));
        }
        if (event.event === "writing")
          status.textContent =
            "Analysing " +
            rows.length +
            " pieces of evidence for " +
            company +
            "…";
        if (event.event === "report") final = event;
      }
      try {
        await stream({ question, previous }, controller.signal, receive);
        if (!final)
          throw new Error("The connection ended early. Retry the question.");
        const { report, model, ms } = final;
        status.className = "status";
        status.textContent = company + " · " + model + " · " + seconds(ms);
        record.append(el("small", question));
        const charts = rows.filter((r) => r.series);
        lead.replaceChildren(...charts.map(chart));
        for (const [key, label] of Object.entries(sections)) {
          const item = report[key];
          if (!item) continue;
          const box = el("div", null, key),
            p = el("p", item.text);
          for (const id of item.refs) p.append(" ", link(rows[id - 1], false));
          box.append(el("h3", label), p);
          article.append(box);
        }
        if (report.gap)
          article.append(
            el(
              "small",
              "Evidence gap · " +
                report.gap[0].toUpperCase() +
                report.gap.slice(1),
              "gap",
            ),
          );
        const timing = el("details"),
          summary = el("summary", "Run details");
        timing.append(
          summary,
          el(
            "p",
            steps.join("   /   ") + "   /   Brief ready · " + seconds(ms),
          ),
        );
        trace.replaceChildren(
          timing,
          el(
            "small",
            "AI-generated analysis. Check the cited sources. Headlines reflect titles only.",
          ),
        );
        actions.append(
          button("Ask a follow-up", () => {
            previous = (
              company +
              " · " +
              question +
              " · " +
              report.answer.text
            ).slice(0, 850);
            $("label").textContent = "Follow-up · " + company;
            q.value = "";
            q.focus();
            form.scrollIntoView({ block: "center" });
          }),
          button("Download brief ↓", () => download(question, final, rows)),
          button("New question", () => reset()),
        );
        if (!previous) examples.hidden = false;
      } catch (err) {
        status.className = "status error";
        status.textContent = controller.signal.aborted
          ? controller.signal.reason === "timeout"
            ? "Research timed out. Retry or inspect any evidence below."
            : "Research cancelled."
          : err instanceof TypeError || err instanceof SyntaxError
            ? "Couldn’t reach the research desk. Please retry."
            : err.message;
        examples.hidden = false;
        if (rows.length) $("details").open = true;
        if (previous) actions.append(button("New question", () => reset()));
      } finally {
        clearTimeout(timeout);
        controller = null;
        q.readOnly = false;
        run.textContent = "Research →";
      }
    };
  }
}
customElements.define("signal-desk", SignalDesk);
