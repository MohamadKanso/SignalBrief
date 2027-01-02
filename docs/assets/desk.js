import { brief } from "./engine.mjs";

const $ = (selector) => document.querySelector(selector);
const el = (tag, text) => {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  return node;
};
const topics = {
  NVIDIA: [
    "How did data center revenue change?",
    "Data center growth",
    "Gross margin",
    "H20",
  ],
  Microsoft: [
    "How did Azure growth change?",
    "Cloud revenue",
    "Operating income",
    "Total revenue",
  ],
};
const tabs = [...document.querySelectorAll(".tabs button")];
const question = $("#question"),
  notes = $("#notes"),
  answer = $("#answer");
let data,
  rules,
  company,
  result,
  customQuestion = "";

async function load(name) {
  const response = await fetch("assets/" + name + ".json");
  if (!response.ok) throw new Error(name);
  return response.json();
}

function clear() {
  result = null;
  answer.hidden = true;
  $("#status").textContent = "";
  $("#quotes").replaceChildren();
  $("#chart").replaceChildren();
  $(".summary h2").textContent = "";
}

function sourceHeader(doc) {
  const header = el("div");
  header.className = "source";
  header.append(el("strong", doc.title));
  if (doc.published_at) {
    header.append(el("span", doc.published_at));
    const link = el("a", "Open release ↗");
    link.href = doc.url;
    link.target = "_blank";
    link.rel = "noreferrer";
    header.append(link);
  }
  return header;
}

const periods = $("#periods");
const scope = $("#scope");
scope.onclick = () => {
  periods.hidden = !periods.hidden;
  scope.setAttribute("aria-expanded", String(!periods.hidden));
};
function selected() {
  return data[company]?.filter(
    (_, i) => periods.querySelectorAll("input")[i].checked,
  );
}
function updateDates() {
  const count = selected().length;
  scope.textContent = "2025 releases · " + count + " of 3 selected ";
  for (const box of periods.querySelectorAll("input"))
    box.disabled = count === 1 && box.checked;
}
function select(name) {
  if (!data) return;
  if (company === "Your text") customQuestion = question.value;
  company = name;
  const pack = data[name];
  tabs.forEach((tab) =>
    tab.setAttribute("aria-pressed", tab.textContent === name),
  );
  notes.hidden = !!pack;
  notes.required = !pack;
  scope.hidden = !pack;
  $("#local").hidden = !!pack;
  periods.replaceChildren();
  periods.hidden = true;
  scope.setAttribute("aria-expanded", "false");
  $("#library").hidden = !pack;
  $("#library").open = false;
  $("#library div").replaceChildren();
  $(".hints").replaceChildren();
  clear();
  if (!pack) {
    question.value = customQuestion;
    $(".hints").textContent =
      "Use keywords from your notes. Your text stays in this tab.";
    notes.focus();
    return;
  }
  for (const doc of pack) {
    const toggle = el("label");
    const input = el("input");
    input.type = "checkbox";
    input.checked = true;
    toggle.append(input, doc.title.split(" · ")[1]);
    periods.append(toggle);
    const article = el("article");
    input.onchange = () => {
      article.hidden = !input.checked;
      updateDates();
      clear();
    };
    article.append(sourceHeader(doc), el("p", doc.content));
    $("#library div").append(article);
  }
  updateDates();
  question.value = topics[name][0];
  $(".hints").append(el("span", "Try"));
  for (const hint of topics[name].slice(1)) {
    const button = el("button", hint);
    button.type = "button";
    button.onclick = () => {
      question.value = hint;
      run(true);
    };
    $(".hints").append(button);
  }
  $("#status").textContent =
    "Run the question above or try a suggested search.";
}

function renderChart(trend) {
  const chart = $("#chart");
  chart.append(el("div", trend.label));
  const bars = el("div");
  bars.className = "bars";
  const max = Math.max(...trend.points.map((p) => p.value));
  trend.points.forEach((p, i) => {
    const col = el("a");
    col.href = "#note-" + i;
    col.setAttribute(
      "aria-label",
      p.period + " " + p.text + " — view evidence",
    );
    const bar = el("div");
    bar.style.height = Math.round((p.value / max) * 95) + "px";
    col.append(el("strong", p.text), bar, el("span", p.period));
    bars.append(col);
  });
  chart.append(bars);
}

function run(scroll) {
  clear();
  const topic = question.value.trim();
  const pack = selected();
  if (!topic || (!pack && !notes.value.trim())) {
    $("#status").textContent = topic
      ? "Paste your notes above."
      : "Enter a question or keywords.";
    return;
  }
  const sources = pack || [
    {
      title: "Your text",
      url: "https://local.invalid/notes",
      content: notes.value,
    },
  ];
  result = brief(topic, sources, rules, !!pack);
  const { evidence, trend, total } = result;
  if (!evidence.length) {
    $("#status").textContent =
      "No matching evidence. Try fewer keywords or choose another source.";
    return;
  }
  answer.hidden = false;
  $("#count").textContent =
    (total > 12 ? "Top 12 of " + total : total) +
    (total === 1 ? " passage" : " passages");
  const title = $(".summary h2");
  $("#chart").hidden = !trend;
  if (trend) {
    const { label, points, change, delta } = trend;
    const first = points[0],
      last = points.at(-1);
    title.append(
      label +
        (change > 0 ? " rose " : change < 0 ? " fell " : " was unchanged "),
    );
    if (change) title.append(el("em", delta), " ");
    title.append(
      "from " +
        first.text +
        " in " +
        first.period +
        " to " +
        last.text +
        " in " +
        last.period +
        ".",
    );
    renderChart(trend);
  } else {
    title.textContent =
      evidence.length === 1 ? "One matching passage" : "Matching passages";
    const excerpt = evidence[0].quote;
    title.textContent =
      excerpt.length > 170 ? excerpt.slice(0, 166) + "…" : excerpt;
    if (evidence.length > 1) {
      const more = el(
        "small",
        "Showing the first match. See all passages below.",
      );
      title.append(more);
    }
  }
  evidence.forEach((e, i) => {
    const doc = sources.find((d) => d.url === e.source_url);
    const article = el("article");
    article.id = "note-" + i;
    const text = el("p");
    let remainder = e.quote;
    for (const value of e.figures) {
      const at = remainder.indexOf(value);
      text.append(remainder.slice(0, at), el("mark", value));
      remainder = remainder.slice(at + value.length);
    }
    text.append(remainder);
    article.append(sourceHeader(doc), text);
    $("#quotes").append(article);
  });
  if (scroll) {
    answer.focus({ preventScroll: true });
    answer.scrollIntoView({
      block: "start",
      behavior: matchMedia("(prefers-reduced-motion: reduce)").matches
        ? "instant"
        : "smooth",
    });
  }
}

$("#save").onclick = () => {
  if (!result) return;
  const link = el("a");
  link.href = URL.createObjectURL(
    new Blob([JSON.stringify(result, null, 2)], { type: "application/json" }),
  );
  link.download = "signalbrief.json";
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 30000);
};
$("form").onsubmit = (event) => {
  event.preventDefault();
  if (data) run(true);
};
$("form").oninput = clear;
tabs.forEach((tab) => (tab.onclick = () => select(tab.textContent)));
Promise.all([load("archives"), load("rules")])
  .then(([packs, vocab]) => {
    data = packs;
    rules = vocab;
    $("#run").disabled = false;
    select("NVIDIA");
  })
  .catch(() => {
    $("#scope").textContent = "Unavailable";
    $("#status").textContent =
      "Could not open the research desk. Reload to try again.";
  });
