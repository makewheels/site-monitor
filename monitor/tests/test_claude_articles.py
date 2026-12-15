from site_monitor import check_claude_articles as c
from site_monitor.report_payload import build_payload
from site_monitor.article_enrichment import enrich_report_payload


def test_links_only_and_retry(monkeypatch, tmp_path):
    monkeypatch.setattr(c, 'runtime_path', lambda _, name: tmp_path / name)
    base = c.get_monitor_source(c.TOPIC)['article_base_url']
    feed = {base + 'old': 'Old'}
    monkeypatch.setattr(c, 'fetch_feed', lambda _: feed)
    pending = tmp_path / c.PENDING
    c.main()
    assert not pending.read_text()
    feed[base + 'new'] = 'New article'
    c.main()
    feed.clear()
    c.main()
    payload = enrich_report_payload(build_payload({c.TOPIC: pending.read_text()}))
    assert payload['items'][0]['entries'][0]['url'] == base + 'new'
    assert 'New article' in payload['full_text']
    c.acknowledge_delivery()
    feed[base + 'new'] = 'New article'
    c.main()
    assert not pending.read_text()


def test_canonical():
    base = c.get_monitor_source(c.TOPIC)['article_base_url']
    xml = '<rss><channel>' + ''.join(f'<item><title>Item</title><link>{u}</link></item>' for u in (base+'new/?a=1', base+'new', 'https://example.org/test')) + '</channel></rss>'
    assert c.parse_feed(xml, base) == {base+'new': 'Item'}
