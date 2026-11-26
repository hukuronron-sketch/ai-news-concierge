"""RSSからニュースの「見出し・短い紹介文・リンク」だけを集める。記事の全文は取りに行かない。"""

import calendar
import html
import re
from datetime import datetime, timedelta, timezone

import feedparser

from feeds import FEEDS, MAX_ARTICLES

JST = timezone(timedelta(hours=9))


def _clean(text: str, limit: int = 200) -> str:
    text = re.sub(r"<[^>]+>", " ", text or "")  # HTMLタグを消す
    text = html.unescape(text)
    text = re.sub(r"\s+", " ", text).strip()
    return text[:limit]


def _published(entry) -> datetime | None:
    t = entry.get("published_parsed") or entry.get("updated_parsed")
    if not t:
        return None
    return datetime.fromtimestamp(calendar.timegm(t), tz=JST)


def fetch_all() -> tuple[list[dict], list[str]]:
    """(記事のリスト, 取得に失敗したRSSの名前リスト) を返す。"""
    articles, failed, seen = [], [], set()

    for feed_name, url in FEEDS:
        try:
            parsed = feedparser.parse(url, agent="ai-news-concierge/0.1")
        except Exception:  # 1つのRSSが壊れていても、ほかは続ける
            failed.append(feed_name)
            continue
        if parsed.get("bozo") and not parsed.entries:
            failed.append(feed_name)
            continue

        for e in parsed.entries:
            title = _clean(e.get("title"), 150)
            link = e.get("link", "")
            # Google News はタイトルの末尾に「 - 配信元」が付くので分ける
            source = (e.get("source") or {}).get("title")
            if " - " in title and feed_name.startswith("Google"):
                title, _, tail = title.rpartition(" - ")
                source = source or tail
            source = source or feed_name.split(" ")[0]

            key = re.sub(r"\s", "", title)
            if not title or not link or key in seen:
                continue
            seen.add(key)

            pub = _published(e)
            articles.append({
                "title": title,
                "snippet": _clean(e.get("summary")),
                "link": link,
                "source": source,
                "published": pub.isoformat() if pub else None,
            })

    # 新しい順に並べて上限まで
    articles.sort(key=lambda a: a["published"] or "", reverse=True)
    articles = articles[:MAX_ARTICLES]
    for i, a in enumerate(articles):
        a["id"] = i
    return articles, failed


if __name__ == "__main__":
    items, failed = fetch_all()
    print(f"{len(items)}件取得しました（失敗: {failed or 'なし'}）")
    for a in items[:10]:
        print("-", a["source"], "|", a["title"])
