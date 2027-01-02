// Browser counterpart to the Python reader. Both consume the same vocabulary
// and extraction patterns. All offsets in exported notes are Unicode points.
export function brief(topic, sources, rules, archive = false) {
  const stop = new Set(rules.ignore.split(" "));
  const numbers = new RegExp(rules.number, "gi");
  function tokens(text) {
    return new Set(
      (text.toLowerCase().match(/[a-z0-9]+/g) || [])
        .filter((word) => !stop.has(word))
        .map((word) =>
          Object.hasOwn(rules.aliases, word) ? rules.aliases[word] : word,
        ),
    );
  }
  const terms = [...tokens(topic)];
  const matches = [];
  for (const doc of sources) {
    const title = tokens(doc.title);
    const specific = terms.filter((t) => !title.has(t));
    const needed = specific.length ? specific : terms;
    if (!needed.length) continue;
    let offset = 0,
      cursor = 0;
    for (const m of doc.content.matchAll(
      /\S[\s\S]*?(?:[.!?](?=\s|$)|(?=\n|$))/gu,
    )) {
      const quote = m[0];
      const words = tokens(quote);
      if (!needed.every((t) => words.has(t))) continue;
      offset += [...doc.content.slice(cursor, m.index)].length;
      cursor = m.index;
      const series = Object.entries(rules.series).find(([prefix]) =>
        quote.startsWith(prefix),
      );
      matches.push({
        source_title: doc.title,
        source_url: doc.url,
        quote,
        start: offset,
        end: offset + [...quote].length,
        relevance: needed.length / words.size,
        label: series?.[1] || null,
        figures: quote.match(numbers) || [],
      });
    }
  }
  if (!archive) matches.sort((a, b) => b.relevance - a.relevance);
  const evidence = matches.slice(0, 12);
  const trend = archive ? compare(evidence) : null;
  return { topic, sources, evidence, trend, total: matches.length };
}

function compare(rows) {
  const label = rows[0]?.label;
  if (
    !label ||
    rows.length < 2 ||
    !rows.every((r) => r.label === label && r.figures.length === 1)
  )
    return null;
  const dollars = rows[0].figures[0].startsWith("$");
  const pattern = dollars
    ? /^\$(\d+(?:\.\d+)?) billion$/
    : /^(\d+(?:\.\d+)?)%$/;
  if (!rows.every((r) => pattern.test(r.figures[0]))) return null;
  const points = rows.map((r) => ({
    period: r.source_title.split(" · ").at(-1),
    value: Number(r.figures[0].match(pattern)[1]),
    text: r.figures[0].replace(" billion", "B"),
  }));
  const change = Number((points.at(-1).value - points[0].value).toFixed(2));
  const delta = dollars
    ? "$" + Math.abs(change) + " billion"
    : Math.abs(change) + " percentage points";
  return { label, points, change, delta };
}
