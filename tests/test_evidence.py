from datetime import datetime, timezone
from email.utils import format_datetime

from service import evidence


def test_filing_rank():
    relevant = "Customers may choose to develop custom chips and compete with our existing line of accelerated computing hardware."
    text = "<table>custom chips" + "a" * 120 + "</table><p>" + relevant + "</p>"
    assert evidence.rank(text, "custom chips") == [relevant]


def test_news_is_bounded_and_filters_clickbait(monkeypatch):
    date = format_datetime(datetime.now(timezone.utc))

    def feed(url):
        assert "news.google.com/rss/" in url

        def item(title, host):
            return f"<item><title>{title}</title><source>Wire</source><pubDate>{date}</pubDate><link>https://{host}/item</link></item>"

        return (
            "<rss><channel>"
            + item("Acme acquires another company", "news.google.com")
            + item("Acme buys other firm", "example.org")
            + item("Acme’s biggest secret hidden in plain sight", "news.google.com")
            + "</channel></rss>"
        )

    monkeypatch.setattr(evidence, "read", lambda url, limit: feed(url))
    rows = evidence.news("Acme", "")
    assert [r["text"] for r in rows] == ["Acme acquires another company"]


def test_partial_coverage(monkeypatch):
    def outage(company):
        raise TimeoutError

    item = dict(kind="Headline", title="Wire", text="Acme opens factory", date="2025-01-01")
    monkeypatch.setattr(evidence, "background", outage)
    monkeypatch.setattr(evidence, "news", lambda *args: [item])
    assert evidence.coverage("Acme", "factory") == [item]
