"""Bounded retrieval from public indexes and primary annual reports."""

import json
import os
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from html import unescape
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen
from xml.etree import ElementTree


def read(url, limit=500_000):
    headers = {"User-Agent": "SignalBrief research " + os.environ["SEC_CONTACT"]}
    with urlopen(Request(url, headers=headers), timeout=3) as r:
        data = r.read(limit + 1)
    if len(data) > limit:
        raise ValueError("Document too large")
    return data.decode("utf8", "replace")


def plain(value):
    return " ".join(unescape(re.sub(r"<[^>]+>", " ", value)).split())


def words(s):
    return set(re.findall(r"[\w]+", s.casefold())) - {
        "the",
        "of",
        "inc",
        "corp",
        "ltd",
        "plc",
        "company",
        "co",
        "and",
    }


def news(company, terms):
    query = urlencode(dict(q=f'"{company}" {terms} when:180d', hl="en-US", gl="US", ceid="US:en"))
    xml = read("https://news.google.com/rss/search?" + query, 1_000_000)
    if "<!doctype" in xml.lower() or "<!entity" in xml.lower():
        return []
    rows = []
    for item in ElementTree.fromstring(xml).findall("./channel/item")[:35]:
        link = item.findtext("link", "")
        title = plain(item.findtext("title", ""))
        publisher = plain(item.findtext("source", ""))[:70]
        if not link.startswith("https://news.google.com/") or len(link) > 2500 or not publisher:
            continue
        try:
            date = parsedate_to_datetime(item.findtext("pubDate", "")).astimezone(timezone.utc)
        except (TypeError, ValueError, OverflowError):
            continue
        if not 0 <= (datetime.now(timezone.utc) - date).days <= 180:
            continue
        headline = title.removesuffix(" - " + publisher)[:240]
        if re.search(
            r"hidden in plain sight|my prediction|millionaire|should you buy|here's why|stock to buy|before you buy|price target|next big|this one|\?$",
            headline,
            re.I,
        ):
            continue
        if not (words(company) & words(headline)) or len(headline) < 15:
            continue
        rows.append(
            dict(
                kind="Headline",
                title=publisher,
                url=link,
                date=date.date().isoformat(),
                text=headline,
            )
        )
    return rows


def background(company):
    title = {
        "apple": "Apple Inc.",
        "amazon": "Amazon (company)",
        "meta": "Meta Platforms",
        "tesla": "Tesla, Inc.",
        "alphabet": "Alphabet Inc.",
        "amd": "AMD",
        "7im": "Seven Investment Management",
    }.get(company.casefold(), company)
    q = urlencode(
        dict(
            action="query",
            prop="extracts|info",
            inprop="url",
            redirects=1,
            titles=title,
            exintro=1,
            explaintext=1,
            exchars=1500,
            format="json",
        )
    )
    pages = json.loads(read("https://en.wikipedia.org/w/api.php?" + q))["query"]["pages"]
    for page in pages.values():
        url = page.get("fullurl", "")
        text = page.get("extract", "")
        if (
            urlsplit(url).netloc != "en.wikipedia.org"
            or not url.startswith("https://")
            or len(text) < 90
            or "may refer to" in text[:160]
        ):
            continue
        if words(company) & words(text + " " + page["title"]):
            return [
                dict(
                    kind="Background",
                    title="Wikipedia · " + page["title"],
                    url=url,
                    text=text[:1450].rsplit(". ", 1)[0].rstrip(".") + ".",
                    date="",
                )
            ]
    return []


def coverage(company, terms):
    jobs = [(background, company), (news, company, "")]
    if terms:
        jobs.append((news, company, terms))
    with ThreadPoolExecutor(max_workers=len(jobs)) as pool:
        futures = [pool.submit(*job) for job in jobs]
        sources = []
        for future in futures:
            try:
                sources.extend(future.result())
            except Exception as e:
                print("Evidence source unavailable", type(e).__name__)
    topics = words(terms)
    sources.sort(
        key=lambda s: (s["kind"] == "Background", len(topics & words(s["text"])), s["date"]),
        reverse=True,
    )
    selected = []
    for row in sources:
        tokens = words(row["text"])
        if any(
            row["title"] == r["title"] or len(tokens & words(r["text"])) >= 0.75 * len(tokens)
            for r in selected
        ):
            continue
        selected.append(row)
    return selected[:6]


def rank(html, terms):
    html = re.sub(r"<(ix:header|script|style|table)\b[^>]*>.*?</\1>", " ", html, flags=re.I | re.S)
    text = plain(re.sub(r"<[^>]+>", "", re.sub(r"</(?:p|div|br)>", "\n", html, flags=re.I)))
    sentences = re.split(r"(?<=[.?!])\s+(?=[A-Z])", text)
    keywords = words(terms)

    def score(s):
        bag = words(s)
        return (
            len(bag & keywords),
            len(bag & {"competition", "risk", "demand", "growth", "customers", "products"}),
        )

    candidates = [
        s
        for s in sentences
        if 90 < len(s) < 660 and not re.search(r"(\d{8}|\bItem \d|table of contents)", s, re.I)
    ]
    return list(dict.fromkeys(sorted(candidates, key=score, reverse=True)))[:3]


def passages(cik, issuer, terms):
    data = json.loads(read(f"https://data.sec.gov/submissions/CIK{cik:010d}.json", 4_000_000))
    if int(data["cik"]) != cik:
        return []
    recent = data["filings"]["recent"]
    index = next(i for i, form in enumerate(recent["form"]) if form in ("10-K", "20-F"))
    acc = recent["accessionNumber"][index].replace("-", "")
    doc = recent["primaryDocument"][index]
    if not re.fullmatch(r"\d{18}", acc) or not re.fullmatch(r"[\w.-]+\.html?", doc):
        return []
    url = f"https://www.sec.gov/Archives/edgar/data/{cik}/{acc}/{doc}"
    excerpts = rank(read(url, 9_000_000), terms)
    return [
        dict(
            kind="Filing excerpt",
            title=issuer + " · " + recent["form"][index],
            date=recent["filingDate"][index],
            url=url,
            text=s,
        )
        for s in excerpts
    ]
