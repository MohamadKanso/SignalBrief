import test from "node:test";
import assert from "node:assert/strict";
import worker, { scope, review, research, financials } from "./index.mjs";

const rows = [
  {
    date: "2025-01-01",
    text: "Revenue $14 billion, operating margin 52.1%.",
    kind: "Financials",
  },
  { kind: "Headline", date: "", text: "Report says 78%." },
];
const check = (text, refs) => review({ answer: { text, refs } }, rows).answer;
test("allow only directory keys, normalise plans and remove duplicate issuers", () => {
  assert.deepEqual(
    scope({
      company: "The company in question is Nvidia.",
      ticker: "nvda",
      peer: "NVDA",
      terms: "AI, chips",
    }),
    { company: "Nvidia", ticker: "NVDA", peer: "", terms: "AI chips" },
  );
  assert.equal(scope({ company: "OpenAI", ticker: "__proto__" }).ticker, "");
  assert.equal(scope({ company: "" }), null);
});
test("citations are real IDs, numbers must be in the cited record", () => {
  assert.equal(
    check("Revenue $14 billion [1].", [1]).text,
    "Revenue $14 billion.",
  );
  assert.equal(check("Profit rose, refs.", [1]).text, "Profit rose.");
  assert.equal(check("Profit rose [refs: [1]].", [1]).text, "Profit rose.");
  assert.equal(check("Profit rose [refs:].", [1]).text, "Profit rose.");
  assert.equal(
    review({ gap: "Missing data [refs: []]" }, rows).gap,
    "Missing data",
  );
  for (const [text, refs] of [
    ["Invalid", [9]],
    ["Fake [6]", [1]],
    ["More at https://example.com", [1]],
    ["Wrong 78%", [1]],
    ["Wrong $14 million", [1]],
    ["Uncited", []],
    ["No", ["1"]],
  ])
    assert.equal(check(text, refs), undefined);
  assert.match(check("Report says 78%.", [2]).text, /Headline evidence only/);
});
test("reject wrong issuer and invalid source hosts", () => {
  assert.throws(() => financials({ ticker: "AAPL", cik: 1 }, "AAPL"));
  assert.throws(() =>
    financials(
      { ticker: "AAPL", cik: 320193, link: "https://example.org/" },
      "AAPL",
    ),
  );
});
test("no evidence produces an explicit error without synthesis", async (t) => {
  t.mock.method(globalThis, "fetch", async () => new Response("[]"));
  const events = [];
  let calls = 0;
  await research(
    {
      AI: {
        run: async () => {
          calls++;
          return { response: { company: "No such company" } };
        },
      },
    },
    { question: "test" },
    (e) => events.push(e),
  );
  assert.equal(calls, 1);
  assert.equal(events.at(-1).event, "error");
});
test("partial sources survive an outage and stream before the model answer", async (t) => {
  const response = { answer: { text: "Revenue $14 billion.", refs: [1] } };
  const plan = { company: "Test", ticker: "NVDA" };
  const results = [plan, response],
    events = [];
  t.mock.method(globalThis, "fetch", async (url) =>
    url.includes("company=")
      ? Response.json([
          {
            ...rows[0],
            kind: "Background",
            url: "https://en.wikipedia.org/wiki/Test",
            title: "Test",
          },
        ])
      : new Response(null, { status: 503 }),
  );
  await research(
    { AI: { run: async () => ({ response: results.shift() }) } },
    { question: "test" },
    (e) => events.push(e),
  );
  assert.ok(
    events.findIndex((e) => e.event === "source") <
      events.findIndex((e) => e.event === "writing"),
  );
  assert.equal(events.at(-1).event, "report");
  assert.equal(events.filter((e) => e.event === "step" && !e.count).length, 2);
});
test("origin, input sizes and request limits enforced before inference", async () => {
  const req = (body, origin = "https://mohamadkanso.github.io") =>
    new Request("https://example.com/research", {
      method: "POST",
      headers: { origin, "Content-Type": "application/json" },
      body: JSON.stringify({ question: body }),
    });
  assert.equal(
    (await worker.fetch(req("test", "https://example.org"))).status,
    403,
  );
  assert.equal((await worker.fetch(req("x".repeat(401)))).status, 400);
  assert.equal(
    (
      await worker.fetch(req("test"), {
        VISITOR: { limit: async () => ({ success: false }) },
      })
    ).status,
    429,
  );
});
