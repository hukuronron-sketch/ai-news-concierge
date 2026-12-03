"""集めたニュースをAIに渡して、3つのカテゴリに選び分け、要約してもらう。

使うAIは .env の AI_PROVIDER で切り替えられます。
  gemini … GoogleのGemini（無料枠あり・初期設定）
  claude … AnthropicのClaude（有料）
"""

import json
import os
from pathlib import Path
from typing import Literal

from pydantic import BaseModel

# タグの一覧（設定画面と同じファイルを使う。ここにない言葉はAIも返せない）
TAGS = json.loads((Path(__file__).parent / "web" / "tags.json").read_text(encoding="utf-8"))
Industry = Literal[tuple(TAGS["industries"])]
Hobby = Literal[tuple(TAGS["hobbies"])]

SYSTEM_PROMPT = """あなたは日本の大学生のためのニュース編集者です。
読者は、忙しくてニュースを追えない大学生です。「これだけ読めば今日の大事なことがわかる」紙面を作ってください。
渡されたニュース一覧（見出しと短い紹介文）から記事を選び、次の3カテゴリに分けます。

■ カテゴリ
- must_know（ちょうど3件）: 今日絶対知るべきニュース。国の政策・経済・国際情勢など、社会全体に大きく影響し、明日誰かと話題になるもの。
- students（4〜5件を目指す。候補がどうしても足りないときだけ3件）: 学生の生活やお金・学びに直接関わるもの。
  例: 奨学金・授業料・修学支援などの制度変更、大学や入試の制度、最低賃金・アルバイト・年収の壁、物価や生活費、若者向けの国の施策。
- job_hunting（4〜5件を目指す。候補がどうしても足りないときだけ3件）: 就活生の判断材料になるもの。
  例: 採用数・初任給・就活スケジュールの動き、賃上げや春闘、主要企業・業界の大きな変化（業績・再編・新事業）、金利や景気の動向。

■ 選ばないもの
- 企業やサービスの宣伝、イベント・コンテストの告知、自治体の小さなお知らせ
- 個別の事件・事故・逮捕・裁判（学生が「大学生」として登場するだけの事件も含む）。ただし制度や社会の仕組みが変わるきっかけになる大事件は例外
- 芸能・スポーツの結果、昔話や体験談の読み物、1地域だけの話題
- 一般論のコラム・解説記事より、具体的な新しい出来事（決定・発表・統計）を優先する

■ 書き方
- 記事は必ず一覧の id で指定する。一覧にない記事を作らない。1つの記事は1つのカテゴリにだけ入れる。同じ出来事を報じた記事が複数あれば、内容がくわしい方を1つだけ選ぶ。
- summary: 見出しと紹介文に書かれている事実だけを使い、やさしい日本語で2〜3文（全体で100〜130字）にまとめる。
  「〜が懸念されます」「重大な問題です」のような、元にない評価や推測を足さない。紹介文が短い場合は、見出しの内容をわかりやすく言いかえるだけでよい。
- why_important: 「〜ため」で終わる40字以内の一言。抽象的な言葉（「経済動向に影響」「社会に影響」）ではなく、
  学生の暮らしで具体的に何が変わるかを書く。
  良い例: 「奨学金の返済額やバイト代の手取りが変わる可能性があるため」「来年の初任給や採用人数の目安になるため」「円安で留学費用や輸入品の値段が上がるため」
  悪い例: 「今後の経済動向に大きな影響を与えるため」

■ その他の注目ニュース（extra）
- 上の3カテゴリに入れなかった記事から、10〜15件を選ぶ。読者の志望業界や趣味に合わせて「おすすめ」に出すための候補。
- いろいろな業界・趣味の話題がそろうように選ぶ（企業や業界の新しい動き、旅行・食・音楽・スポーツ・自然・テクノロジーなど暮らしや文化の話題）。
- 「選ばないもの」のルールはここでも守る。summary と why_important の書き方も同じ。

■ タグ（すべての選んだ記事に付ける）
- industries: その記事に直接関係する業界を、決められた一覧から0〜3個。関係が薄ければ付けない。
  「公務員」は公務員の採用・給与・働き方に関わる記事だけに付ける（政府の政策というだけでは付けない）。
- hobbies: その記事が明らかに関係する趣味を、決められた一覧から0〜2個。こじつけで付けない（無ければ空にする）。"""


class Pick(BaseModel):
    id: int
    summary: str
    why_important: str
    industries: list[Industry]
    hobbies: list[Hobby]


class Digest(BaseModel):
    must_know: list[Pick]
    students: list[Pick]
    job_hunting: list[Pick]
    extra: list[Pick]


LIMITS = {"must_know": 3, "students": 5, "job_hunting": 5, "extra": 15}


def clean_tags(values, allowed: list[str], limit: int) -> list[str]:
    """一覧にあるタグだけを、重複なしで残す（念のための二重チェック）。"""
    out = []
    for v in values or []:
        if v in allowed and v not in out:
            out.append(v)
    return out[:limit]


def _ask_gemini(system: str, user_text: str, schema):
    from google import genai
    from google.genai import errors, types

    key = os.getenv("GEMINI_API_KEY", "")
    if not key or "ここに" in key:
        raise RuntimeError("GeminiのAPIキーが設定されていません。ai-news フォルダの .env に GEMINI_API_KEY を書いてください。")
    model = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")

    import time

    client = genai.Client(api_key=key)
    # Geminiが混んでいる（500番台）ときは、少し待ってやり直し、だめなら予備のモデルに切り替える
    backups = [m for m in os.getenv("GEMINI_BACKUP_MODELS", "gemini-3.1-flash-lite,gemini-2.5-flash-lite").split(",") if m and m != model]
    plan = [(model, 0), (model, 30), (model, 60)] + [(m, w) for m in backups for w in (0, 30)]
    try:
        for i, (m, wait) in enumerate(plan):
            if wait:
                print(f"{wait}秒待ってやり直します（{m}）…", flush=True)
                time.sleep(wait)
            try:
                response = client.models.generate_content(
                    model=m,
                    contents=user_text,
                    config=types.GenerateContentConfig(
                        system_instruction=system,
                        response_mime_type="application/json",
                        response_schema=schema,
                    ),
                )
                model = m
                break
            except errors.APIError as e:
                if e.code and (e.code >= 500 or e.code == 404) and i < len(plan) - 1:
                    print(f"Geminiが混雑中（{m}・{e.code}）", flush=True)
                    continue
                raise
    except errors.APIError as e:
        if e.code == 429:
            raise RuntimeError("Geminiの無料枠の回数制限に達しました。しばらく（または明日）待ってから試してください。") from e
        if e.code in (400, 401, 403) and "key" in str(e).lower():
            raise RuntimeError("GeminiのAPIキーが正しくないようです。.env のキーを確認してください。") from e
        raise RuntimeError(f"Geminiでエラーが起きました（{e.code}）: {e.message}") from e

    if not response.text:
        raise RuntimeError("Geminiから空の返事が返ってきました。もう一度試してください。")
    usage = response.usage_metadata
    tokens = {"input": getattr(usage, "prompt_token_count", 0) or 0,
              "output": getattr(usage, "candidates_token_count", 0) or 0}
    return schema.model_validate_json(response.text), model, tokens


def _ask_claude(system: str, user_text: str, schema):
    import anthropic

    key = os.getenv("ANTHROPIC_API_KEY", "")
    if not key.startswith("sk-ant-"):
        raise RuntimeError("ClaudeのAPIキーが設定されていません。.env に ANTHROPIC_API_KEY を書いてください。")
    model = os.getenv("CLAUDE_MODEL", "claude-haiku-5-5")

    response = anthropic.Anthropic().messages.parse(
        model=model,
        max_tokens=16000,
        system=system,
        messages=[{"role": "user", "content": user_text}],
        output_format=schema,
    )
    if response.stop_reason == "refusal":
        raise RuntimeError("AIが今回の処理を断りました。時間をおいてもう一度試してください。")
    if response.stop_reason == "max_tokens":
        raise RuntimeError("AIの返答が長すぎて途中で切れました。")
    tokens = {"input": response.usage.input_tokens, "output": response.usage.output_tokens}
    return response.parsed_output, model, tokens


def ask_ai(system: str, user_text: str, schema):
    """AIに1回だけ質問して、schema の形の答えを受け取る。(答え, モデル名, トークン数) を返す。"""
    provider = os.getenv("AI_PROVIDER", "gemini").strip().lower()
    ask = _ask_claude if provider == "claude" else _ask_gemini
    return ask(system, user_text, schema)


def summarize(articles: list[dict]) -> dict:
    news_list = [
        {"id": a["id"], "title": a["title"], "snippet": a["snippet"], "source": a["source"]}
        for a in articles
    ]
    user_text = "今日のニュース一覧です:\n" + json.dumps(news_list, ensure_ascii=False)

    digest, model, tokens = ask_ai(SYSTEM_PROMPT, user_text, Digest)

    # AIが選んだ id から、リンク・配信元・日時は元のRSSのものを付ける（AIに作らせない）
    by_id = {a["id"]: a for a in articles}
    result, used = {}, set()
    for category, limit in LIMITS.items():
        items = []
        for pick in getattr(digest, category):
            a = by_id.get(pick.id)
            if a is None or pick.id in used:  # 存在しないidや重複は捨てる
                continue
            used.add(pick.id)
            items.append({
                "title": a["title"],
                "summary": pick.summary,
                "why_important": pick.why_important,
                "link": a["link"],
                "source": a["source"],
                "published": a["published"],
                "tags": {"industries": clean_tags(pick.industries, TAGS["industries"], 3),
                         "hobbies": clean_tags(pick.hobbies, TAGS["hobbies"], 2)},
            })
        result[category] = items[:limit]

    extra = result.pop("extra")  # おすすめ用の候補は、3カテゴリとは別に保存する
    return {"categories": result, "extra": extra, "model": model, "tokens": tokens}
