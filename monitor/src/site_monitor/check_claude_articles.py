"""Claude Articles RSS: report new links only, without AI or audio generation."""
import json
from pathlib import Path
import re
import sys
from urllib.parse import urlsplit
from xml.etree import ElementTree

import requests

from .monitor_config import get_monitor_source, runtime_path

TOPIC = "claude_articles"
STATE_FILE = "claude_articles_state.json"
PENDING = "claude_articles_pending.txt"
HEADERS = {"User-Agent": "Mozilla/5.0"}


def _canonical_url(value, base):
    parts = urlsplit(value)
    origin = urlsplit(base)
    if (parts.scheme, parts.netloc) != (origin.scheme, origin.netloc):
        return None
    if not re.fullmatch(re.escape(origin.path) + r"[a-zA-Z0-9_-]+/?", parts.path):
        return None
    return parts._replace(path=parts.path.rstrip("/"), query="", fragment="").geturl()


def parse_feed(content, base):
    articles = {}
    for item in ElementTree.fromstring(content).findall("./channel/item"):
        try:
            url = _canonical_url((item.findtext("link") or "").strip(), base)
        except ValueError:
            continue
        if not url or url in articles:
            continue
        title = " ".join((item.findtext("title") or "").split()) or url.rsplit("/", 1)[-1]
        articles[url] = title.translate(str.maketrans("[]<>@*`", "［］＜＞＠＊｀"))
    if not articles:
        raise ValueError("RSS contains no valid articles")
    return articles


def load_state():
    path = Path(runtime_path("state", STATE_FILE))
    if not path.exists():
        return {"known_urls": [], "pending": {}}
    return json.loads(path.read_text(encoding="utf-8"))


def save_state(state):
    path = Path(runtime_path("state", STATE_FILE))
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(state, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temporary.replace(path)


def record_feed(articles):
    state = load_state()
    known = set(state["known_urls"])
    pending = state["pending"]
    if not known and not pending:
        state["known_urls"] = sorted(articles)
        save_state(state)
        return
    for url, article in articles.items():
        if url not in known:
            pending.setdefault(url, article)
    save_state(state)


def fetch_feed(config):
    response = requests.get(config["rss_url"], headers=HEADERS, timeout=20)
    response.raise_for_status()
    return parse_feed(response.content, config["article_base_url"])


def acknowledge_delivery():
    state = load_state()
    state["known_urls"] = sorted(set(state["known_urls"]).union(state["pending"]))
    state["pending"] = {}
    save_state(state)


def main():
    try:
        record_feed(fetch_feed(get_monitor_source(TOPIC)))
    except (requests.RequestException, ValueError, ElementTree.ParseError) as exc:
        print(f"Claude Articles RSS 获取失败: {type(exc).__name__}", file=sys.stderr)
        if not load_state()["pending"]:
            raise SystemExit(1)
    pending = load_state()["pending"]
    body = "\n\n".join(f"[{title}]({url})" for url, title in pending.items())
    Path(runtime_path("pending", PENDING)).write_text(body, encoding="utf-8")


if __name__ == "__main__":
    main()
