"""週1回の処理: 直近7日分の保存済みニュースを読み、AIに1回だけ「今週のまとめ」を作ってもらう。

使い方:
  python weekly.py                         … 本番（AIを1回使う）
  python weekly.py --dummy                 … 練習用（AIを使わない。無料）
  python weekly.py --date 2026-12-06       … その日までの7日分でまとめる（試し用）

保存先: data/weekly/2026-W49.json と data/weekly/index.json（手元では data-local/weekly/）
"""

import json
import re
import sys
from datetime import date, datetime, timedelta

from pydantic import BaseModel

from fetch_news import JST
from generate import DATA_DIR, load_day

WEEKLY_DIR = DATA_DIR / "weekly"
CATEGORY_NAMES = {"must_know": "今日絶対知るべき", "students": "学生向け", "job_hunting": "就活生向け"}

SYSTEM_PROMPT = """あなたは日本の大学生のためのニュース編集者です。
渡されるのは、この1週間に毎日選ばれたニュース（タイトル・要約・なぜ重要か）の一覧です。
忙しい大学生が日曜の夜に3分で読んで「今週何があったか」がわかるまとめを作ってください。

■ 作るもの
- top_topics: 今週の重要トピックをちょうど5つ。同じ出来事や続報（例: 円安の記事が3日続いた）は1つのトピックにまとめる。
  - title: トピックの見出し（25字以内）
  - summary: 今週の流れがわかる2文（80字前後）
  - why_important: 学生の暮らし・お金・進路で何が変わるかを「〜ため」で終わる40字以内の一言で
  - ids: もとにした記事の id（1〜3個）
- students: 学生向けの今週の動き
  - overview: 全体の流れを2文で
  - points: 押さえておきたい点を3つ（それぞれ40字以内）
  - ids: もとにした記事の id（1〜4個）
- job_hunting: 就活生が押さえるべき今週の動き（形は students と同じ）

■ ルール
- 一覧に書かれている事実だけを使う。書かれていない数字や推測を足さない。
- id は必ず一覧にあるものを使う。"""


class Topic(BaseModel):
    title: str
    summary: str
    why_important: str
    ids: list[int]


class Trend(BaseModel):
    overview: str
    points: list[str]
    ids: list[int]


class WeeklyDigest(BaseModel):
    top_topics: list[Topic]
    students: Trend
    job_hunting: Trend


def collect(end: date, include_dummy: bool = False) -> tuple[list[str], list[dict]]:
    """end の日を含む週（月曜〜end）の記事を集める。日曜に動けば月〜日のちょうど7日分。(使った日付, 記事リスト) を返す。"""
    days, items = [], []
    for i in range(end.weekday(), -1, -1):
        day = f"{end - timedelta(days=i):%Y-%m-%d}"
        data = load_day(day)
        if not data or (data.get("model") == "dummy" and not include_dummy):  # 練習データは本番のまとめに使わない
            continue
        days.append(day)
        for cat, arts in data.get("categories", {}).items():
            for a in arts:
                items.append({**a, "date": day, "category": cat, "id": len(items)})
    return days, items


def _ref(a: dict) -> dict:
    """まとめに付ける元記事の情報（リンクは元のデータのものを使う）。"""
    return {k: a.get(k) for k in ("title", "link", "source", "date")}


def _refs(ids: list[int], items: list[dict], limit: int) -> list[dict]:
    seen, out = set(), []
    for i in ids:
        if 0 <= i < len(items) and i not in seen:
            seen.add(i)
            out.append(_ref(items[i]))
    return out[:limit]


def _dummy(items: list[dict]) -> WeeklyDigest:
    topics = [Topic(title=a["title"][:25], summary="（練習モードのため仮の文です）" + a["summary"][:50],
                    why_important="練習モードの仮の説明です", ids=[a["id"]]) for a in items[:5]]
    trend = lambda cat: Trend(overview="（練習モードのため仮の文です）", points=["仮の点1", "仮の点2", "仮の点3"],
                              ids=[a["id"] for a in items if a["category"] == cat][:3])
    return WeeklyDigest(top_topics=topics, students=trend("students"), job_hunting=trend("job_hunting"))


def update_index() -> list[dict]:
    weeks = []
    for p in WEEKLY_DIR.glob("*-W*.json"):
        d = json.loads(p.read_text(encoding="utf-8"))
        weeks.append({"id": d["week"], "start": d["start"], "end": d["end"]})
    weeks.sort(key=lambda w: w["id"], reverse=True)
    (WEEKLY_DIR / "index.json").write_text(
        json.dumps({"weeks": weeks, "latest": weeks[0]["id"] if weeks else None}, ensure_ascii=False, indent=2),
        encoding="utf-8")
    return weeks


def run(dummy: bool = False, end: date | None = None) -> dict:
    now = datetime.now(JST)
    end = end or now.date()
    days, items = collect(end, include_dummy=dummy)
    if not items:
        raise RuntimeError("この7日間に保存されたニュースがありません。先に毎日のニュースを保存してください。")

    if dummy:
        digest, model, tokens = _dummy(items), "dummy", {"input": 0, "output": 0}
    else:
        from summarize import ask_ai
        news = [{"id": a["id"], "date": a["date"], "category": CATEGORY_NAMES.get(a["category"], a["category"]),
                 "title": a["title"], "summary": a["summary"], "why_important": a["why_important"]} for a in items]
        digest, model, tokens = ask_ai(SYSTEM_PROMPT, "今週のニュース一覧です:\n" + json.dumps(news, ensure_ascii=False),
                                       WeeklyDigest)

    iso = end.isocalendar()
    week_id = f"{iso.year}-W{iso.week:02d}"
    monday = end - timedelta(days=end.weekday())
    trend = lambda t: {"overview": t.overview, "points": t.points[:4], "articles": _refs(t.ids, items, 4)}
    result = {
        "week": week_id,
        "start": f"{monday:%Y-%m-%d}",
        "end": f"{monday + timedelta(days=6):%Y-%m-%d}",
        "days_used": days,
        "generated_at": now.isoformat(timespec="seconds"),
        "model": model,
        "tokens": tokens,
        "top_topics": [{"title": t.title, "summary": t.summary, "why_important": t.why_important,
                        "articles": _refs(t.ids, items, 3)} for t in digest.top_topics[:5]],
        "students": trend(digest.students),
        "job_hunting": trend(digest.job_hunting),
    }
    WEEKLY_DIR.mkdir(parents=True, exist_ok=True)
    (WEEKLY_DIR / f"{week_id}.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    update_index()
    return result


if __name__ == "__main__":
    end_arg = sys.argv[sys.argv.index("--date") + 1] if "--date" in sys.argv else None
    if end_arg and not re.match(r"^\d{4}-\d{2}-\d{2}$", end_arg):
        raise SystemExit("--date は 2026-12-06 のような形で書いてください。")
    r = run(dummy="--dummy" in sys.argv, end=date.fromisoformat(end_arg) if end_arg else None)
    print(f"完了: {r['week']}（{r['start']}〜{r['end']}）を保存しました。使った日: {len(r['days_used'])}日分、"
          f"モデル: {r['model']}、トークン 入力{r['tokens']['input']} / 出力{r['tokens']['output']}")
    for t in r["top_topics"]:
        print("・", t["title"], "→", t["why_important"])
