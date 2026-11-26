"""集めたニュースをAIに渡して、3つのカテゴリに選び分け、要約してもらう。

使うAIは .env の AI_PROVIDER で切り替えられます。
  gemini … GoogleのGemini（無料枠あり・初期設定）
  claude … AnthropicのClaude（有料）
"""

import json
import os

from pydantic import BaseModel

SYSTEM_PROMPT = """あなたは日本の大学生のためのニュース編集者です。
渡されたニュース一覧（見出しと短い紹介文）から記事を選び、次の3カテゴリに分けてください。

- must_know: 今日絶対知るべきニュース（社会全体への影響が大きいもの）ちょうど3件
- students: 学生向け重要ニュース（学費・奨学金・大学・アルバイト・生活費・若者に関わる制度など）3〜5件
- job_hunting: 就活生向け重要ニュース（採用動向・業界の動き・企業の大きな変化・景気や金利など）3〜5件

ルール:
- 記事は必ず一覧の id で指定する。一覧にない記事を作らない。
- 1つの記事は1つのカテゴリにだけ入れる。似た内容の記事は1つにまとめて選ぶ。
- summary は、見出しと紹介文に書かれている事実だけを使い、やさしい日本語で3文程度（全体で120字前後）にまとめる。書かれていないことを推測で足さない。
- why_important は「〜のため」「〜から」で終わる一言（40字以内）で、大学生の生活・お金・進路にどう関係するかを書く。
  例: 日銀が政策変更 → 「就活や家計、ローン金利に影響するため」
- スポーツの結果・芸能ゴシップ・事件事故の速報だけの記事は、よほど影響が大きくない限り選ばない。"""


class Pick(BaseModel):
    id: int
    summary: str
    why_important: str


class Digest(BaseModel):
    must_know: list[Pick]
    students: list[Pick]
    job_hunting: list[Pick]


LIMITS = {"must_know": 3, "students": 5, "job_hunting": 5}


def _ask_gemini(user_text: str) -> tuple[Digest, str, dict]:
    from google import genai
    from google.genai import errors, types

    key = os.getenv("GEMINI_API_KEY", "")
    if not key or "ここに" in key:
        raise RuntimeError("GeminiのAPIキーが設定されていません。ai-news フォルダの .env に GEMINI_API_KEY を書いてください。")
    model = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")

    client = genai.Client(api_key=key)
    try:
        response = client.models.generate_content(
            model=model,
            contents=user_text,
            config=types.GenerateContentConfig(
                system_instruction=SYSTEM_PROMPT,
                response_mime_type="application/json",
                response_schema=Digest,
            ),
        )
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
    return Digest.model_validate_json(response.text), model, tokens


def _ask_claude(user_text: str) -> tuple[Digest, str, dict]:
    import anthropic

    key = os.getenv("ANTHROPIC_API_KEY", "")
    if not key.startswith("sk-ant-"):
        raise RuntimeError("ClaudeのAPIキーが設定されていません。.env に ANTHROPIC_API_KEY を書いてください。")
    model = os.getenv("CLAUDE_MODEL", "claude-haiku-5-5")

    response = anthropic.Anthropic().messages.parse(
        model=model,
        max_tokens=16000,
        system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": user_text}],
        output_format=Digest,
    )
    if response.stop_reason == "refusal":
        raise RuntimeError("AIが今回の処理を断りました。時間をおいてもう一度試してください。")
    if response.stop_reason == "max_tokens":
        raise RuntimeError("AIの返答が長すぎて途中で切れました。")
    tokens = {"input": response.usage.input_tokens, "output": response.usage.output_tokens}
    return response.parsed_output, model, tokens


def summarize(articles: list[dict]) -> dict:
    news_list = [
        {"id": a["id"], "title": a["title"], "snippet": a["snippet"], "source": a["source"]}
        for a in articles
    ]
    user_text = "今日のニュース一覧です:\n" + json.dumps(news_list, ensure_ascii=False)

    provider = os.getenv("AI_PROVIDER", "gemini").strip().lower()
    ask = _ask_claude if provider == "claude" else _ask_gemini
    digest, model, tokens = ask(user_text)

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
            })
        result[category] = items[:limit]

    return {"categories": result, "model": model, "tokens": tokens}
