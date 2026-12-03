"""1日1回の処理: ニュース取得 → AI要約 → 日付ごとのファイルに保存して、日付一覧を更新する。

使い方:
  python generate.py                      … 本番（AIを使う）
  python generate.py --dummy              … 練習用（AIを使わず、見た目の確認だけ。無料）
  python generate.py --dummy --date 2026-12-01  … 練習用に、日付を指定して保存する

保存先:
  GitHub上の自動実行 … data/        （リポジトリに記録され、公開ページから読まれる）
  自分のパソコン     … data-local/  （試し用。GitHubには上げない）
"""

import json
import os
import re
import sys
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv

from fetch_news import JST, fetch_all

ROOT = Path(__file__).parent
load_dotenv(ROOT / ".env")
DATA_DIR = ROOT / (os.getenv("DATA_DIR") or ("data" if os.getenv("GITHUB_ACTIONS") else "data-local"))
DATE_FILE = re.compile(r"^\d{4}-\d{2}-\d{2}\.json$")


def _dummy_categories(articles: list[dict]) -> dict:
    tags = json.loads((ROOT / "web" / "tags.json").read_text(encoding="utf-8"))
    ind, hob = tags["industries"], tags["hobbies"]

    def item(a):
        i = a["id"]  # 練習用に、順番にタグを割り当てる（AIは使わない）
        return {**{k: a[k] for k in ("title", "link", "source", "published")},
                "summary": "（練習モードのため要約はありません）" + (a["snippet"][:60] or ""),
                "why_important": "練習モードの仮の説明です",
                "tags": {"industries": [ind[i % len(ind)]], "hobbies": [hob[i % len(hob)]] if i % 2 else []}}
    return {"categories": {"must_know": [item(a) for a in articles[0:3]],
                           "students": [item(a) for a in articles[3:7]],
                           "job_hunting": [item(a) for a in articles[7:11]]},
            "extra": [item(a) for a in articles[11:26]],
            "model": "dummy", "tokens": {"input": 0, "output": 0}}


def update_index() -> list[str]:
    """data フォルダにある日付ファイルを数えて、index.json（新しい順の日付一覧）を作り直す。"""
    dates = sorted((p.stem for p in DATA_DIR.glob("*.json") if DATE_FILE.match(p.name)), reverse=True)
    index = {"dates": dates, "latest": dates[0] if dates else None}
    (DATA_DIR / "index.json").write_text(json.dumps(index, ensure_ascii=False, indent=2), encoding="utf-8")
    return dates


def run(dummy: bool = False, date: str | None = None) -> dict:
    articles, failed = fetch_all()
    if not articles:
        raise RuntimeError("ニュースを1件も取得できませんでした。インターネット接続を確認してください。")

    if dummy:
        digest = _dummy_categories(articles)
    else:
        from summarize import summarize
        digest = summarize(articles)

    now = datetime.now(JST)
    day = date or f"{now:%Y-%m-%d}"
    digest.update({
        "date": day,
        "generated_at": now.isoformat(timespec="seconds"),
        "article_count": len(articles),
        "failed_feeds": failed,
    })

    DATA_DIR.mkdir(exist_ok=True)
    # 日付ごとに別のファイル。同じ日に2回動いたときだけ、その日の分を新しくする
    (DATA_DIR / f"{day}.json").write_text(json.dumps(digest, ensure_ascii=False, indent=2), encoding="utf-8")
    update_index()
    return digest


def load_day(day: str) -> dict | None:
    path = DATA_DIR / f"{day}.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


if __name__ == "__main__":
    date_arg = sys.argv[sys.argv.index("--date") + 1] if "--date" in sys.argv else None
    if date_arg and not re.match(r"^\d{4}-\d{2}-\d{2}$", date_arg):
        raise SystemExit("--date は 2026-12-01 のような形で書いてください。")
    d = run(dummy="--dummy" in sys.argv, date=date_arg)
    print(f"完了: {d['date']} 分を保存しました（{d['article_count']}件から選択、モデル: {d['model']}、"
          f"トークン 入力{d['tokens']['input']} / 出力{d['tokens']['output']}）→ {DATA_DIR}")
    for cat, items in d["categories"].items():
        print(f"[{cat}] {len(items)}件")
