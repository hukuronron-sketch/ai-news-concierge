"""1日1回の処理: ニュース取得 → AI要約 → data フォルダに保存。

使い方:
  python generate.py          … 本番（Claude APIを使う。料金がかかる）
  python generate.py --dummy  … 練習用（APIを使わず、見た目の確認だけ。無料）
"""

import json
import sys
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv

from fetch_news import JST, fetch_all

DATA_DIR = Path(__file__).parent / "data"
LATEST = DATA_DIR / "latest.json"


def _dummy_categories(articles: list[dict]) -> dict:
    def item(a):
        return {**{k: a[k] for k in ("title", "link", "source", "published")},
                "summary": "（練習モードのため要約はありません）" + (a["snippet"][:60] or ""),
                "why_important": "練習モードの仮の説明です"}
    return {"categories": {"must_know": [item(a) for a in articles[0:3]],
                           "students": [item(a) for a in articles[3:7]],
                           "job_hunting": [item(a) for a in articles[7:11]]},
            "model": "dummy", "tokens": {"input": 0, "output": 0}}


def run(dummy: bool = False) -> dict:
    load_dotenv(Path(__file__).parent / ".env")
    articles, failed = fetch_all()
    if not articles:
        raise RuntimeError("ニュースを1件も取得できませんでした。インターネット接続を確認してください。")

    if dummy:
        digest = _dummy_categories(articles)
    else:
        from summarize import summarize
        digest = summarize(articles)

    now = datetime.now(JST)
    digest.update({
        "generated_at": now.isoformat(timespec="seconds"),
        "article_count": len(articles),
        "failed_feeds": failed,
    })

    DATA_DIR.mkdir(exist_ok=True)
    text = json.dumps(digest, ensure_ascii=False, indent=2)
    (DATA_DIR / f"{now:%Y-%m-%d}.json").write_text(text, encoding="utf-8")
    LATEST.write_text(text, encoding="utf-8")
    return digest


def load_latest() -> dict | None:
    if not LATEST.exists():
        return None
    return json.loads(LATEST.read_text(encoding="utf-8"))


if __name__ == "__main__":
    d = run(dummy="--dummy" in sys.argv)
    print(f"完了: {d['article_count']}件から選びました（モデル: {d['model']}、"
          f"使ったトークン 入力{d['tokens']['input']} / 出力{d['tokens']['output']}）")
    for cat, items in d["categories"].items():
        print(f"[{cat}] {len(items)}件")
