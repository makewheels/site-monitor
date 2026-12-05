from site_monitor.daily_summary import daily_delivery_payload


def test_trending_is_checked_every_day():
    trending = {"topic": "github_trending", "status": "content", "body": "trending"}
    other = {"topic": "anthropic_engineering", "status": "content", "body": "article"}
    payload = {"date": "2026-11-30", "items": [trending, other]}

    delivered = daily_delivery_payload(payload)
    assert delivered["items"] == [trending, other]
    assert "trending" in delivered["full_text"]

    # 旧版按单双日过滤；现在每天检查，趋势内容由 checker 自己决定有没有变化
    payload["date"] = "2026-12-01"
    delivered = daily_delivery_payload(payload)
    assert delivered["items"] == [trending, other]

    other["status"] = "no_update"
    trending["status"] = "no_update"
    assert daily_delivery_payload(payload) is None
