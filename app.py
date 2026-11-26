"""画面を表示する小さなWebサーバー。  起動: python app.py → ブラウザで http://localhost:5000"""

from datetime import datetime, timedelta

from flask import Flask, flash, get_flashed_messages, redirect, render_template, request, url_for

from fetch_news import JST
from generate import load_latest, run

app = Flask(__name__)
app.secret_key = "local-only"  # 画面にメッセージを出すためだけの値（自分のPC用）

CATEGORIES = [
    ("must_know", "今日絶対知るべきニュース", "🔥"),
    ("students", "学生向け重要ニュース", "🎓"),
    ("job_hunting", "就活生向け重要ニュース", "💼"),
]
COOLDOWN = timedelta(minutes=10)  # 押しすぎによるAPI料金の無駄づかいを防ぐ


@app.template_filter("jst")
def jst(value: str | None) -> str:
    if not value:
        return ""
    return datetime.fromisoformat(value).astimezone(JST).strftime("%m/%d %H:%M")


@app.route("/")
def index():
    return render_template(
        "index.html", data=load_latest(), categories=CATEGORIES, public=False,
        messages=get_flashed_messages(),
        css_href=url_for("static", filename="style.css"), refresh_url=url_for("refresh"),
    )


@app.post("/refresh")
def refresh():
    latest = load_latest()
    dummy = request.form.get("dummy") == "1"
    if latest and not dummy and latest.get("model") != "dummy":
        last = datetime.fromisoformat(latest["generated_at"])
        if datetime.now(JST) - last < COOLDOWN:
            flash("さっき更新したばかりです。10分ほどあけてからもう一度押してください。")
            return redirect(url_for("index"))
    try:
        run(dummy=dummy)
        flash("最新のニュースに更新しました。")
    except Exception as e:  # 初心者向けに、原因を画面に出す
        flash(f"更新に失敗しました: {e}")
    return redirect(url_for("index"))


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=True)
