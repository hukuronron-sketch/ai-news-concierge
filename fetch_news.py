"""RSSからニュースの「見出し・短い紹介文・リンク」だけを集める。記事の全文は取りに行かない。"""

import calendar
import html
import re
from datetime import datetime, timedelta, timezone

import feedparser

from feeds import (BLOCKED_SOURCES, BLOCKED_TITLE_WORDS, FEEDS, MAX_AGE_DAYS,
                   MAX_ARTICLES, PER_FEED)

JST = timezone(timedelta(hours=9))


def _clean(text: str, limit: int = 200) -> str:
    text = re.sub(r"<[^>]+>", " ", text or "")  # HTMLタグを消す
    text = html.unescape(text)
    text = re.sub(r"\s+", " ", text).strip()
    return text[:limit]


def clean_title(title: str) -> str:
    """見出しについている、記事と関係ない飾りの文字を取りのぞく。"""
    title = re.sub(r"^写真・図版（\d+枚目）\s*[|｜]\s*", "", title)          # 写真・図版（1枚目）|
    title = re.sub(r"（\d{4}年\d{1,2}月\d{1,2}日掲載）.*$", "", title)       # （2026年11月26日掲載）｜RKC…
    title = re.sub(r"\s*[|｜]\s*[^|｜]*(ニュース|NEWS|News|新聞|プレスリリース)[^|｜]*$", "", title)  # ｜〇〇ニュース
    title = re.sub(r"（(リセマム|KOREA WAVE|共同通信|時事通信)）$", "", title)  # 末尾の（配信元）
    return title.strip(" 　|｜")


def is_blocked(title: str, source: str) -> bool:
    if any(s.lower() in (source or "").lower() for s in BLOCKED_SOURCES):
        return True
    return any(w in title for w in BLOCKED_TITLE_WORDS)


def _published(entry) -> datetime | None:
    t = entry.get("published_parsed") or entry.get("updated_parsed")
    if not t:
        return None
    return datetime.fromtimestamp(calendar.timegm(t), tz=JST)


def fetch_all() -> tuple[list[dict], list[str]]:
    """(記事のリスト, 取得に失敗したRSSの名前リスト) を返す。"""
    articles, failed, seen = [], [], set()
    oldest = datetime.now(JST) - timedelta(days=MAX_AGE_DAYS)

    for feed_name, url in FEEDS:
        try:
            parsed = feedparser.parse(url, agent="ai-news-concierge/0.1")
        except Exception:  # 1つのRSSが壊れていても、ほかは続ける
            failed.append(feed_name)
            continue
        if parsed.get("bozo") and not parsed.entries:
            failed.append(feed_name)
            continue

        taken = 0
        for e in parsed.entries:
            if taken >= PER_FEED:
                break
            raw_title = _clean(e.get("title"), 200)
            link = e.get("link", "")
            # Google News はタイトルの末尾に「 - 配信元」が付くので分ける
            source = (e.get("source") or {}).get("title")
            if " - " in raw_title and feed_name.startswith("Google"):
                raw_title, _, tail = raw_title.rpartition(" - ")
                source = source or tail
            source = source or feed_name.split(" ")[0]

            if not raw_title or not link or is_blocked(raw_title, source):
                continue
            title = clean_title(raw_title)
            if source.startswith("Yahoo"):  # Yahoo!ニュースは末尾に（元の配信元）が付く
                title = re.sub(r"（[^（）0-9]{1,20}）$", "", title)
            title = title[:120]
            pub = _published(e)
            if pub and pub < oldest:
                continue
            key = re.sub(r"\s", "", title)
            if key in seen:
                continue
            seen.add(key)
            taken += 1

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
    for a in items:
        print("-", a["source"], "|", a["title"])
